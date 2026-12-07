FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    HOME=/home/user \
    MY_AGENT_WORKSPACE=/home/user/app/workspace \
    MY_AGENT_DB=/home/user/app/my_agent.db

RUN useradd -m -u 1000 user
WORKDIR /home/user/app

COPY --chown=user:user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user server/ ./server/
RUN mkdir -p /home/user/app/workspace /home/user/app/server/static/apks && chown -R user:user /home/user/app

USER user
EXPOSE 7860

CMD ["python3", "server/cloud_gateway.py"]
