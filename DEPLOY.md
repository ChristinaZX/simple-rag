# Simple RAG Deployment Guide

这个项目现在可以作为一个 HTTP API 部署到公网。部署后主要用两个接口：

- `GET /health`：检查服务是否启动。
- `POST /query`：提交问题并返回 RAG 回答。

## 1. 本地准备

复制环境变量模板：

```bash
cp .env.example .env
```

Windows PowerShell 可以用：

```powershell
Copy-Item .env.example .env
```

然后编辑 `.env`，至少填入：

```env
DASHSCOPE_API_KEY=你的阿里云百炼Key
API_TOKEN=一个只有你知道的随机字符串
```

注意：`.env` 不要提交到 GitHub。

## 2. 本地用 Docker 启动

先启动 API、Milvus、etcd、MinIO：

```bash
docker compose up -d --build
```

第一次启动后，需要把 `docs/` 里的 PDF 写入 Milvus：

```bash
docker compose run --rm api python ingest.py ./docs
```

测试服务：

```bash
curl http://localhost:8000/health
```

测试提问：

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer 你的API_TOKEN" \
  -d '{"question":"这篇论文研究了什么？","top_k":5}'
```

Windows PowerShell 可以用：

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/query `
  -Headers @{ Authorization = "Bearer 你的API_TOKEN" } `
  -ContentType "application/json" `
  -Body '{"question":"这篇论文研究了什么？","top_k":5}'
```

## 3. 部署到云服务器

推荐新手用一台 Ubuntu 22.04 云服务器，例如阿里云 ECS、腾讯云 CVM 或 AWS EC2。服务器建议至少 2 核 4G，Milvus 比普通 Web 服务更吃内存。

服务器上安装 Docker：

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
```

重新登录服务器后，拉取代码：

```bash
git clone 你的仓库地址 simple-rag
cd simple-rag
cp .env.example .env
```

编辑 `.env`，填入 `DASHSCOPE_API_KEY` 和 `API_TOKEN`。

启动服务：

```bash
docker compose up -d --build
docker compose run --rm api python ingest.py ./docs
```

如果云服务器安全组放行了 8000 端口，就可以访问：

```text
http://你的服务器公网IP:8000/health
```

## 4. 配置域名和 HTTPS

生产环境不建议直接暴露 `:8000`，建议用 Nginx 反向代理到本机 8000 端口。

安装 Nginx 和 Certbot：

```bash
sudo apt update
sudo apt install -y nginx certbot python3-certbot-nginx
```

新建 Nginx 配置：

```nginx
server {
    server_name api.your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

申请 HTTPS 证书：

```bash
sudo certbot --nginx -d api.your-domain.com
```

之后就可以访问：

```text
https://api.your-domain.com/health
```

## 5. 常用运维命令

查看日志：

```bash
docker compose logs -f api
```

重启：

```bash
docker compose restart api
```

更新代码后重新构建：

```bash
git pull
docker compose up -d --build
```

重新导入文档：

```bash
docker compose run --rm api python ingest.py ./docs
```

注意：当前 `ingest.py` 每次会删除并重建 `rag_docs` 集合，所以重新导入会覆盖旧知识库。
