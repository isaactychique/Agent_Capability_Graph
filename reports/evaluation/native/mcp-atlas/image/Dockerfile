FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y python3 python3-pip git && rm -rf /var/lib/apt/lists/*
RUN pip3 install --break-system-packages mcp-server-git==2026.7.10 mcp==1.30.0
RUN npm install --global @modelcontextprotocol/server-filesystem@2026.7.10
RUN mkdir -p /data/repos && git clone https://github.com/Atamyrat2005/snake-game.git /data/repos/snake-game && git -C /data/repos/snake-game checkout 93c5c9a0c9105ef08c3042e6433f2e504998932b
WORKDIR /data
CMD ["sleep","infinity"]
