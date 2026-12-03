FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 AOC_DATA_DIR=/repo/data
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client curl ca-certificates && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 1000 --create-home aoc
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Claude Code CLI for the Review button; auth comes from CLAUDE_CODE_OAUTH_TOKEN in .env.
USER aoc
RUN curl -fsSL https://claude.ai/install.sh | bash
ENV PATH=/home/aoc/.local/bin:$PATH
COPY app ./app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
