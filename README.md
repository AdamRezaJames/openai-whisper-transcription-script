# OpenAI Whisper Video Transcription Script

Automated video transcription system using OpenAI Whisper with AWS S3 and PostgreSQL integration.
This is only an example of a usage script of using OpenAI Whisper.

## Features
- Batch transcription of video files from AWS S3
- PostgreSQL database integration for course management
- Automatic VTT and JSON output generation
- Duplicate detection to skip already processed files

## Prerequisites
### Windows (using Chocolatey)
```bash
choco install ffmpeg
```
### macOS (using Homebrew)
```bash
brew install ffmpeg
```

### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install ffmpeg
```

## Setup
1. **Install FFmpeg** (see Prerequisites above)
2. Install Python dependencies: `pip install -r requirements.txt` or `uv add -r requirements.txt`
3. Create `.env` file with your credentials
4. Run: `python main.py` or `uv run ./main.py`


## Environment Variables
```
DB_HOST=your_db_host
DB_DATABASE=your_db_name
DB_USERNAME=your_db_user
DB_PASSWORD=your_db_password
DB_PORT=your_db_port

BUCKET=your_s3_bucket_name
FOLDER=your_folder
FILE_DOMAIN=https://your-domain.com/
```

## Notes
- PyTorch is a must, please refer to for more detailed dependencies [OpenAI Whisper's GitHub repository][whisper-repo]
- FFmpeg is required for Whisper to process audio/video files
- Ensure FFmpeg is in your system PATH after installation
- Test FFmpeg installation with: `ffmpeg -version`

[whisper-repo]: https://github.com/openai/whisper?tab=readme-ov-file