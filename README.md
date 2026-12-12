# Telugu Roman Caption Studio

A starter FastAPI website that accepts a Telugu video and produces a Roman-Telugu-captioned MP4 plus an SRT file.

## Deploy
1. Push this folder to a GitHub repository.
2. Create a Docker web service on Render using that repository.
3. Add `OPENAI_API_KEY` as a secret environment variable in Render.
4. Deploy.

Requires FFmpeg in the container and an OpenAI API key with API billing enabled. Never commit the API key.

## Important limitations
This is an early prototype, not production-ready. Telugu transliteration is rule-based and will need correction for colloquial speech, names, and spelling. Subtitle timing is estimated evenly across the clip rather than aligned to spoken words. Files are stored on local temporary storage and may not persist across restarts. Add authentication, file cleanup, durable storage, upload limits, and proper timed transcription before public use.
