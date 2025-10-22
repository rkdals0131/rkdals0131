#!/usr/bin/env python3
"""
GIF Compression Tool (ffmpeg-based)
Target size에 맞춰 GIF 파일을 자동으로 압축합니다.
ffmpeg를 사용하여 고속 압축을 수행합니다.
"""

import os
import json
import subprocess
from pathlib import Path

# ==================== CONFIGURATION ====================
# 압축할 GIF 파일 경로 (절대경로 또는 상대경로)
INPUT_GIF_PATH = "assets/mpc_morai/본선_완주_테스트_6x.gif"

# 목표 파일 크기 (MB 단위)
TARGET_SIZE_MB = 99.9

# 출력 파일명 suffix
OUTPUT_SUFFIX = "_compressed"

# 압축 설정
COLOR_PALETTE_START = 256  # 시작 팔레트 크기 (2-256)
COLOR_PALETTE_STEP = 32    # 팔레트 감소 단계
COLOR_PALETTE_MIN = 64     # 최소 팔레트 크기

# FPS 조정 활성화 여부 (True면 FPS도 줄임)
ENABLE_FPS_REDUCTION = True
FPS_REDUCTION_FACTOR = 0.85  # FPS 감소 비율 (0.85 = 15% 감소)
FPS_MIN = 5.0  # 최소 FPS

# 해상도 조정 활성화 여부 (True면 해상도도 줄임)
ENABLE_RESOLUTION_REDUCTION = True
RESOLUTION_REDUCTION_FACTOR = 0.9  # 해상도 감소 비율 (0.9 = 10% 감소)
RESOLUTION_MIN_WIDTH = 320  # 최소 너비

# Dithering 옵션 (bayer:bayer_scale=N, floyd_steinberg, sierra2, sierra2_4a, none)
# bayer_scale: 0-5, 높을수록 디더링 강함 (파일 크기 증가하지만 품질 향상)
DITHER_MODE = "bayer:bayer_scale=2"

# ffmpeg 스레드 수 (0 = 자동)
FFMPEG_THREADS = 0

# 디버그 출력 활성화
VERBOSE = True
# ======================================================


def get_file_size_mb(filepath):
    """파일 크기를 MB 단위로 반환"""
    return os.path.getsize(filepath) / (1024 * 1024)


def check_ffmpeg():
    """ffmpeg 설치 여부 확인"""
    try:
        subprocess.run(
            ['ffmpeg', '-version'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def get_gif_info(filepath):
    """ffprobe를 사용하여 GIF 파일 정보 추출"""
    try:
        cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_streams',
            '-show_format',
            filepath
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        
        stream = data['streams'][0]
        width = stream.get('width', 0)
        height = stream.get('height', 0)
        
        # FPS 계산
        fps_str = stream.get('r_frame_rate', '10/1')
        if '/' in fps_str:
            num, den = map(int, fps_str.split('/'))
            fps = num / den if den != 0 else 10.0
        else:
            fps = float(fps_str)
        
        # 프레임 수
        frames = int(stream.get('nb_frames', 0))
        if frames == 0:
            # nb_frames가 없으면 duration과 fps로 추정
            duration = float(data['format'].get('duration', 0))
            if duration > 0:
                frames = int(duration * fps)
        
        return {
            'width': width,
            'height': height,
            'fps': fps,
            'frames': frames
        }
    except Exception as e:
        if VERBOSE:
            print(f"⚠ ffprobe 실패, 기본값 사용: {e}")
        return {
            'width': 0,
            'height': 0,
            'fps': 10.0,
            'frames': 0
        }


def compress_gif(input_path, output_path, fps=None, width=None, height=None, palette_size=256):
    """
    ffmpeg를 사용하여 GIF 파일을 압축
    
    Args:
        input_path: 입력 GIF 경로
        output_path: 출력 GIF 경로
        fps: 목표 FPS (None이면 원본 유지)
        width: 목표 너비 (None이면 원본 유지)
        height: 목표 높이 (None이면 원본 유지)
        palette_size: 색상 팔레트 크기 (2-256)
    """
    # 필터 체인 구성
    filters = []
    
    # FPS 조정
    if fps is not None:
        filters.append(f'fps={fps}')
    
    # 해상도 조정
    if width is not None and height is not None:
        # lanczos 알고리즘으로 고품질 리사이징
        filters.append(f'scale={width}:{height}:flags=lanczos')
    
    # 팔레트 생성 필터
    palette_filter = f"split[s0][s1];[s0]palettegen=max_colors={palette_size}:stats_mode=diff[p];[s1][p]paletteuse=dither={DITHER_MODE}"
    
    if filters:
        filter_complex = ','.join(filters) + f'[scaled];[scaled]{palette_filter}'
    else:
        filter_complex = palette_filter
    
    # ffmpeg 명령어 구성
    cmd = [
        'ffmpeg',
        '-i', input_path,
        '-filter_complex', filter_complex,
        '-threads', str(FFMPEG_THREADS),
        '-y',  # 덮어쓰기
        output_path
    ]
    
    # 실행
    try:
        subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True
        )
        return True
    except subprocess.CalledProcessError as e:
        if VERBOSE:
            print(f"❌ ffmpeg 실행 실패: {e}")
            print(f"stderr: {e.stderr.decode()}")
        return False


def optimize_to_target_size(input_path, output_path, target_size_mb):
    """
    목표 크기에 맞춰 GIF를 최적화
    """
    # 입력 파일 정보
    input_size_mb = get_file_size_mb(input_path)
    info = get_gif_info(input_path)
    
    original_width = info['width']
    original_height = info['height']
    original_fps = info['fps']
    
    if VERBOSE:
        print(f"\n{'='*60}")
        print(f"입력 파일: {input_path}")
        print(f"{'='*60}")
        print(f"파일 크기: {input_size_mb:.2f} MB")
        print(f"해상도: {original_width}x{original_height}")
        print(f"프레임 수: {info['frames']}")
        print(f"FPS: {original_fps:.2f}")
        print(f"목표 크기: {target_size_mb:.2f} MB")
        print(f"{'='*60}\n")
    
    # 이미 목표 크기보다 작으면 고품질로 복사
    if input_size_mb <= target_size_mb:
        if VERBOSE:
            print(f"✓ 이미 목표 크기보다 작습니다. 최적화만 진행합니다.")
        success = compress_gif(
            input_path, 
            output_path,
            fps=None,
            width=None,
            height=None,
            palette_size=COLOR_PALETTE_START
        )
        if success and VERBOSE:
            final_size = get_file_size_mb(output_path)
            print(f"✓ 완료: {final_size:.2f} MB")
        return
    
    # 압축 시도
    palette_size = COLOR_PALETTE_START
    target_fps = original_fps
    target_width = original_width
    target_height = original_height
    attempt = 0
    
    # 반복 압축 시도
    while True:
        attempt += 1
        
        # 임시 파일로 저장 (.tmp.gif로 확장자 유지)
        temp_output = str(output_path).replace('.gif', '.tmp.gif')
        
        if VERBOSE:
            print(f"시도 #{attempt}: palette={palette_size}, fps={target_fps:.1f}, resolution={target_width}x{target_height}")
        
        success = compress_gif(
            input_path, 
            temp_output,
            fps=target_fps if target_fps != original_fps else None,
            width=target_width if target_width != original_width else None,
            height=target_height if target_height != original_height else None,
            palette_size=palette_size
        )
        
        if not success:
            if os.path.exists(temp_output):
                os.remove(temp_output)
            if VERBOSE:
                print(f"❌ 압축 실패")
            break
        
        output_size_mb = get_file_size_mb(temp_output)
        
        if VERBOSE:
            print(f"  → 결과 크기: {output_size_mb:.2f} MB ({output_size_mb/input_size_mb*100:.1f}%)")
        
        # 목표 크기 달성
        if output_size_mb <= target_size_mb:
            os.rename(temp_output, output_path)
            if VERBOSE:
                print(f"\n{'='*60}")
                print(f"✓ 압축 완료!")
                print(f"출력 파일: {output_path}")
                print(f"최종 크기: {output_size_mb:.2f} MB")
                print(f"압축률: {(1 - output_size_mb/input_size_mb)*100:.1f}%")
                print(f"최종 설정: {target_width}x{target_height}, {target_fps:.1f}fps, {palette_size} colors")
                print(f"{'='*60}\n")
            return
        
        # 정리
        os.remove(temp_output)
        
        # 다음 시도를 위한 파라미터 조정
        if palette_size > COLOR_PALETTE_MIN:
            # 팔레트 크기 감소
            palette_size = max(COLOR_PALETTE_MIN, palette_size - COLOR_PALETTE_STEP)
        elif ENABLE_FPS_REDUCTION and target_fps > FPS_MIN:
            # FPS 감소
            palette_size = COLOR_PALETTE_START  # 팔레트 리셋
            target_fps = max(FPS_MIN, target_fps * FPS_REDUCTION_FACTOR)
            if VERBOSE:
                print(f"  → FPS 감소: {target_fps:.1f}fps\n")
        elif ENABLE_RESOLUTION_REDUCTION and target_width > RESOLUTION_MIN_WIDTH:
            # 해상도 감소
            palette_size = COLOR_PALETTE_START  # 팔레트 리셋
            target_fps = original_fps  # FPS 리셋
            target_width = int(target_width * RESOLUTION_REDUCTION_FACTOR)
            target_height = int(target_height * RESOLUTION_REDUCTION_FACTOR)
            if VERBOSE:
                print(f"  → 해상도 감소: {target_width}x{target_height}\n")
        else:
            # 더 이상 조정할 파라미터가 없음
            if VERBOSE:
                print(f"\n⚠ 경고: 목표 크기 달성 실패. 최대한 압축된 버전을 저장합니다.")
            
            compress_gif(
                input_path,
                output_path,
                fps=target_fps if target_fps != original_fps else None,
                width=target_width if target_width != original_width else None,
                height=target_height if target_height != original_height else None,
                palette_size=COLOR_PALETTE_MIN
            )
            
            final_size = get_file_size_mb(output_path)
            if VERBOSE:
                print(f"최종 크기: {final_size:.2f} MB")
            break


def main():
    """메인 함수"""
    # ffmpeg 설치 확인
    if not check_ffmpeg():
        print("❌ 오류: ffmpeg가 설치되어 있지 않습니다.")
        print("다음 명령어로 설치하세요:")
        print("  Ubuntu/Debian: sudo apt install ffmpeg")
        print("  macOS: brew install ffmpeg")
        print("  Arch: sudo pacman -S ffmpeg")
        return
    
    # 경로 설정
    script_dir = Path(__file__).parent
    input_path = script_dir / INPUT_GIF_PATH
    
    if not input_path.exists():
        print(f"❌ 오류: 입력 파일을 찾을 수 없습니다: {input_path}")
        return
    
    # 출력 경로 생성
    output_filename = input_path.stem + OUTPUT_SUFFIX + input_path.suffix
    output_path = input_path.parent / output_filename
    
    # 압축 실행
    optimize_to_target_size(str(input_path), str(output_path), TARGET_SIZE_MB)


if __name__ == "__main__":
    main()

