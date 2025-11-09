#!/usr/bin/env python3
"""
Generate GitHub-styled PDF from README.md
"""
import os
import re
import requests
from pathlib import Path
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration

def get_github_css():
    """GitHub markdown CSS style"""
    return """
    @page {
        margin: 2cm;
        size: A4;
    }
    body {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif;
        font-size: 14px;
        line-height: 1.6;
        color: #24292f;
        background-color: white;
        max-width: 980px;
        margin: 0 auto;
        padding: 20px;
    }
    h1 {
        font-size: 2em;
        font-weight: 600;
        padding-bottom: 0.3em;
        border-bottom: 1px solid #d0d7de;
        margin-top: 24px;
        margin-bottom: 16px;
    }
    h2 {
        font-size: 1.5em;
        font-weight: 600;
        padding-bottom: 0.3em;
        border-bottom: 1px solid #d0d7de;
        margin-top: 24px;
        margin-bottom: 16px;
    }
    h3 {
        font-size: 1.25em;
        font-weight: 600;
        margin-top: 24px;
        margin-bottom: 16px;
    }
    h4 {
        font-size: 1em;
        font-weight: 600;
        margin-top: 24px;
        margin-bottom: 16px;
    }
    p {
        margin-top: 0;
        margin-bottom: 16px;
    }
    code {
        background-color: rgba(175,184,193,0.2);
        padding: 0.2em 0.4em;
        margin: 0;
        font-size: 85%;
        border-radius: 6px;
        font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace;
    }
    pre {
        background-color: #f6f8fa;
        border-radius: 6px;
        padding: 16px;
        overflow: auto;
        font-size: 85%;
        line-height: 1.45;
    }
    pre code {
        background-color: transparent;
        padding: 0;
        border-radius: 0;
    }
    ul, ol {
        padding-left: 2em;
        margin-top: 0;
        margin-bottom: 16px;
    }
    li + li {
        margin-top: 0.25em;
    }
    strong {
        font-weight: 600;
    }
    em {
        font-style: italic;
    }
    hr {
        height: 0.25em;
        padding: 0;
        margin: 24px 0;
        background-color: #d0d7de;
        border: 0;
    }
    img {
        max-width: 100%;
        box-sizing: content-box;
        background-color: white;
    }
    div[align="center"] {
        text-align: center;
        margin: 16px 0;
    }
    div[align="center"] img {
        display: inline-block;
        margin: 8px;
    }
    a {
        color: #0969da;
        text-decoration: none;
    }
    a:hover {
        text-decoration: underline;
    }
    blockquote {
        padding: 0 1em;
        color: #57606a;
        border-left: 0.25em solid #d0d7de;
        margin: 0 0 16px 0;
    }
    """

def render_markdown_with_github_api(markdown_content):
    """Use GitHub API to render markdown"""
    url = "https://api.github.com/markdown"
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "Content-Type": "application/json"
    }
    data = {
        "text": markdown_content,
        "mode": "gfm"  # GitHub Flavored Markdown
    }

    try:
        response = requests.post(url, json=data, headers=headers, timeout=10)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"GitHub API failed: {e}")
        return None

def convert_relative_image_paths(html_content, base_path):
    """Convert relative image paths to absolute file:// URLs"""
    def replace_src(match):
        src = match.group(1)
        if src.startswith(('http://', 'https://', 'data:')):
            return match.group(0)

        # Convert relative path to absolute
        abs_path = os.path.abspath(os.path.join(base_path, src))
        if os.path.exists(abs_path):
            file_url = f'file://{abs_path}'
            return f'src="{file_url}"'
        return match.group(0)

    return re.sub(r'src="([^"]+)"', replace_src, html_content)

def generate_pdf(readme_path, output_pdf):
    """Generate PDF from README.md"""
    readme_path = Path(readme_path)
    base_dir = readme_path.parent

    # Read markdown
    with open(readme_path, 'r', encoding='utf-8') as f:
        markdown_content = f.read()

    print("Rendering markdown with GitHub API...")
    html_body = render_markdown_with_github_api(markdown_content)

    if not html_body:
        print("Failed to render with GitHub API")
        return False

    # Convert image paths to absolute
    print("Converting image paths...")
    html_body = convert_relative_image_paths(html_body, base_dir)

    # Create full HTML document
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
        {get_github_css()}
        </style>
    </head>
    <body>
        <div class="markdown-body">
        {html_body}
        </div>
    </body>
    </html>
    """

    # Generate PDF
    print("Generating PDF...")
    font_config = FontConfiguration()
    html = HTML(string=html_content, base_url=str(base_dir))
    css = CSS(string=get_github_css(), font_config=font_config)

    html.write_pdf(output_pdf, stylesheets=[css], font_config=font_config)
    print(f"PDF generated: {output_pdf}")
    return True

if __name__ == "__main__":
    readme_path = "/home/user/rkdals0131/README.md"
    output_pdf = "/home/user/rkdals0131/portfolio.pdf"

    if generate_pdf(readme_path, output_pdf):
        print("✓ Success!")
        print(f"Output: {output_pdf}")
    else:
        print("✗ Failed to generate PDF")
