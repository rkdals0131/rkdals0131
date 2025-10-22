#!/usr/bin/env python3
"""
GIF Split Tool (ffmpeg-based)
GIF 파일을 등분할합니다.
target_size와 target_split 중 더 strict한 조건에 맞춰 분할합니다.
"""

import os
import json
import subprocess
from pathlib import Path

# ==================== CONFIGURATION ====================
# 분할할 GIF 파일 경로 (절대경로 또는 상대경로)
INPUT_GIF_PATH = "assets/mpc_morai/예선_완주_테스트x3.gif"

# 목표 파일 크기 (MB 단위) - 각 분할된 파일이 이 크기 이하가 되도록
TARGET_SIZE_MB = 80.0

# 목표 분할 개수 - 최소한 이만큼 분할
TARGET_SPLIT = 4

# 출력 파일명 패턴 (숫자가 자동으로 붙음)
OUTPUT_SUFFIX = "_part"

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
        
        # Duration 추출
        duration = float(data['format'].get('duration', 0))
        
        # 프레임 수
        frames = int(stream.get('nb_frames', 0))
        if frames == 0 and duration > 0:
            frames = int(duration * fps)
        
        return {
            'width': width,
            'height': height,
            'fps': fps,
            'frames': frames,
            'duration': duration
        }
    except Exception as e:
        if VERBOSE:
            print(f"⚠ ffprobe 실패: {e}")
        return None


def split_gif(input_path, output_dir, base_name, num_splits, duration):
    """
    GIF 파일을 등분할
    
    Args:
        input_path: 입력 GIF 경로
        output_dir: 출력 디렉토리
        base_name: 출력 파일 기본 이름
        num_splits: 분할 개수
        duration: 전체 재생 시간(초)
    
    Returns:
        성공한 분할 파일 리스트
    """
    segment_duration = duration / num_splits
    output_files = []
    
    for i in range(num_splits):
        start_time = i * segment_duration
        
        # 출력 파일명
        output_filename = f"{base_name}{OUTPUT_SUFFIX}{i+1}.gif"
        output_path = output_dir / output_filename
        
        if VERBOSE:
            print(f"  분할 {i+1}/{num_splits}: {start_time:.2f}s ~ {start_time + segment_duration:.2f}s", end=" ")
        
        # ffmpeg 명령어
        cmd = [
            'ffmpeg',
            '-i', input_path,
            '-ss', str(start_time),
            '-t', str(segment_duration),
            '-threads', str(FFMPEG_THREADS),
            '-y',
            str(output_path)
        ]
        
        try:
            subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True
            )
            
            if os.path.exists(output_path):
                size_mb = get_file_size_mb(output_path)
                output_files.append(str(output_path))
                if VERBOSE:
                    print(f"✓ ({size_mb:.2f} MB)")
            else:
                if VERBOSE:
                    print("❌ 파일 생성 실패")
        
        except subprocess.CalledProcessError as e:
            if VERBOSE:
                print(f"❌ ffmpeg 실패")
                stderr = e.stderr.decode() if e.stderr else ""
                if stderr:
                    print(f"    에러: {stderr[:200]}")
    
    return output_files


def calculate_splits(file_size_mb, target_size_mb, target_split):
    """
    필요한 분할 개수 계산 (더 strict한 조건 선택)
    
    Args:
        file_size_mb: 원본 파일 크기 (MB)
        target_size_mb: 목표 파일 크기 (MB)
        target_split: 목표 분할 개수
    
    Returns:
        실제 분할 개수
    """
    # target_size 기준으로 필요한 분할 개수
    splits_by_size = int(file_size_mb / target_size_mb) + (1 if file_size_mb % target_size_mb > 0 else 0)
    
    # 둘 중 더 많이 분할해야 하는 것 선택 (더 strict)
    return max(splits_by_size, target_split)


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
    
    # 파일 정보 추출
    file_size_mb = get_file_size_mb(input_path)
    info = get_gif_info(str(input_path))
    
    if info is None:
        print("❌ 오류: GIF 파일 정보를 읽을 수 없습니다.")
        return
    
    if info['duration'] <= 0:
        print("❌ 오류: GIF 파일의 재생 시간을 알 수 없습니다.")
        return
    
    # 분할 개수 계산
    num_splits = calculate_splits(file_size_mb, TARGET_SIZE_MB, TARGET_SPLIT)
    
    if VERBOSE:
        print(f"\n{'='*60}")
        print(f"입력 파일: {input_path}")
        print(f"{'='*60}")
        print(f"파일 크기: {file_size_mb:.2f} MB")
        print(f"해상도: {info['width']}x{info['height']}")
        print(f"프레임 수: {info['frames']}")
        print(f"FPS: {info['fps']:.2f}")
        print(f"재생 시간: {info['duration']:.2f}초")
        print(f"\n분할 계산:")
        print(f"  - target_size 기준: {int(file_size_mb / TARGET_SIZE_MB) + (1 if file_size_mb % TARGET_SIZE_MB > 0 else 0)}분할 필요 ({file_size_mb:.0f}MB ÷ {TARGET_SIZE_MB:.0f}MB)")
        print(f"  - target_split 기준: {TARGET_SPLIT}분할 필요")
        print(f"  → 최종 결정: {num_splits}분할 (더 strict한 조건)")
        print(f"{'='*60}\n")
    
    # 분할 실행
    output_dir = input_path.parent
    base_name = input_path.stem
    
    print(f"{num_splits}등분 시작...\n")
    output_files = split_gif(
        str(input_path),
        output_dir,
        base_name,
        num_splits,
        info['duration']
    )
    
    # 결과 출력
    if output_files:
        print(f"\n{'='*60}")
        print(f"✓ 분할 완료! {len(output_files)}개 파일 생성됨")
        print(f"{'='*60}")
        total_size = 0
        for i, filepath in enumerate(output_files, 1):
            size_mb = get_file_size_mb(filepath)
            total_size += size_mb
            filename = Path(filepath).name
            print(f"  {i}. {filename} ({size_mb:.2f} MB)")
        print(f"\n총 크기: {total_size:.2f} MB (원본: {file_size_mb:.2f} MB)")
        print(f"{'='*60}\n")
    else:
        print("\n❌ 분할 실패")


if __name__ == "__main__":
    main()

