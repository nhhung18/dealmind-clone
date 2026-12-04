# Triển khai DealMind lên một VM Google Cloud

> Soạn ngày 2026-10-07 từ cấu hình trong repo (`Dockerfile`, `docker-compose.yml`, `.env.example`,
> `src/config.py`, các route proxy của frontend).
>
> **Đã kiểm tra:**
> - Build frontend production thành công.
> - Thử hành vi kiểm `Origin` của `next start` khi đứng sau reverse proxy (mục 2.3).
> - Trên bản build production có `DEALMIND_OPEN_ALL_FEATURES=1`, cả 7 route bị khóa đều mở lại (mục 2.1).
>
> **Chưa kiểm tra:** chưa chạy thử toàn bộ quy trình trên GCP thật và GitHub Actions. Sau lần deploy
> đầu tiên, sửa lại tài liệu ở chỗ nào thực tế khác với hướng dẫn.

Bản deploy này dùng để **demo pitching**: mở mọi chức năng, nạp dữ liệu giả và dùng tài khoản demo.
Toàn bộ hệ thống chạy bằng Docker Compose trên **một VM Compute Engine nhỏ** (`e2-medium`: 2 vCPU,
4 GB RAM). Cách này giống `./dev.sh` nhất: vẫn PostgreSQL/pgvector và MinIO như local; embedding RAG
gọi OpenAI (`text-embedding-3-small`).

---

## 1. Kiến trúc

```text
Internet ──HTTPS 443──▶ ┌──────────────────── VM dealmind-vm (e2-medium, Ubuntu 24.04) ─────────────────┐
                        │  Caddy :80/:443  (tự xin chứng chỉ Let's Encrypt)                           │
                        │     │                                                                       │
                        │     ▼                                                                       │
                        │  frontend :3000  (next start) ──▶ backend :8000 (FastAPI, không mở ra ngoài) │
                        │                                     │         │          │                  │
                        │                                     ▼         ▼          └──▶ Internet:     │
                        │                                  db:5432   minio:9000     OpenAI, Gemini,   │
                        │                                  pgvector  file upload    ElevenLabs        │
                        │  Volume Docker trên đĩa VM: postgres, minio, backend (/app/data)            │
                        └─────────────────────────────────────────────────────────────────────────────┘
SSH qua IAP (gcloud hoặc MobaXterm qua tunnel); tùy chọn mở cổng 22 cho riêng IP quản trị (mục 6.5)
Snapshot đĩa hằng ngày · pg_dump hằng đêm

Merge vào main ─▶ GitHub Actions: CI ─(WIF + SSH qua IAP)─▶ chép mã nguồn (git archive) lên VM
                 └─▶ VM: docker compose build → migrate → up -d   (không dùng container registry)
```

| Local (`docker-compose.yml` + `dev.sh`) | Trên VM (`deploy/vm/docker-compose.yml`) |
|---|---|
| `db`, `minio` mở cổng ra `127.0.0.1` | Giữ nguyên service nhưng **không mở cổng**, chỉ nói chuyện trong mạng Docker |
| `backend` chạy `--reload`, mount mã nguồn | Chạy image đã build, không mount mã nguồn, không mở cổng |
| `npm run dev` | Image `frontend` chạy `next start` |
| `pgadmin` với mật khẩu `admin` | Không deploy; dùng `docker compose exec db psql` hoặc SSH tunnel |
| — | `caddy`: HTTPS + reverse proxy, là service duy nhất mở cổng 80/443 |
| — | `dozzle`: xem log mọi container qua web ở `LOGS_DOMAIN`, sau basic auth của Caddy (mục 9.1) |

Backend không được để lộ ra Internet. Các route `/api/voice/*` (TTS, nhận dạng, chỉ số camera) và
`/api/scenario/*` không kiểm đăng nhập; chúng chỉ an toàn khi đứng sau proxy Next.js.

### 1.1. Vì sao chọn VM thay vì Cloud Run

| | VM + Docker Compose | Cloud Run |
|---|---|---|
| Chi phí ước tính/tháng (asia-southeast1) | ~35–45 USD | ~150 USD (backend phải luôn bật, Cloud SQL) |
| Sửa code / cấu hình | Không | Thay MinIO bằng GCS (chưa kiểm chứng), mount `data/scenario` bằng GCS FUSE, cấu hình VPC cho backend nội bộ |
| Backend có trạng thái trong bộ nhớ (`TurnStore`, worker nạp tài liệu, job dựng kịch bản) | Tự nhiên: 1 tiến trình | Phải ép đúng 1 instance, CPU luôn cấp, nên mất lợi thế tự co giãn |
| Vận hành | Tự lo cập nhật OS, backup, giám sát | Google lo phần lớn |
| Lúc deploy | Gián đoạn ~1 phút khi khởi động lại container | Không gián đoạn |

Ở giai đoạn hiện tại VM hợp lý hơn. Chỉ nên chuyển sang Cloud Run khi trạng thái của backend đã được
đưa vào DB hoặc một hàng đợi bền, để chạy được nhiều instance.

---

## 2. Hạn chế cần biết trước khi deploy

### 2.1. Mở mọi chức năng bằng `DEALMIND_OPEN_ALL_FEATURES=1`

Mặc định, các route sau trả 503 trên mọi bản `next build` (`NODE_ENV=production`):

| Route | Chức năng |
|---|---|
| `app/api/practice-chat/[...path]` | Phòng luyện chat và phòng gọi |
| `app/api/voice/transcribe`, `tts`, `vision` | Nhận dạng/đọc giọng, chỉ số camera |
| `app/api/scenario-studio/[[...path]]` | Xưởng kịch bản |
| `app/api/fact-check` | Fact-check |

Bản demo trên VM đặt `DEALMIND_OPEN_ALL_FEATURES: "1"` cho frontend (mục 5.1), nên các route này
không còn bị khóa. Các bước kiểm tra khác vẫn giữ nguyên: đúng `Origin`, đúng đăng nhập, đúng vai trò.
Biến này được đọc lúc chạy, nên không cần build lại image; xóa biến rồi
`docker compose up -d frontend` là khóa lại.

Cái giá phải trả khi mở hết, nhóm đã chấp nhận vì chỉ dùng dữ liệu giả để demo:

- Trang `/login` hiện sẵn tài khoản demo. Ai có link cũng đăng nhập được và tiêu quota
  OpenAI/Gemini/ElevenLabs của nhóm.
- Kho legacy của xưởng kịch bản (`data/scenario`) dùng chung, chưa cô lập theo công ty.

Để giảm rủi ro:

- đặt giới hạn chi tiêu trên OpenAI và Gemini;
- không đăng link công khai;
- tắt VM sau buổi pitching (mục 9.8);
- không dùng bản này cho dữ liệu thật.

### 2.2. Dữ liệu demo

Chạy `backend.db.seed` và `backend.db.demo_seed` (mục 7.3) để có:

- tenant `DEMO` với bốn tài khoản sale/trưởng nhóm/quản trị công ty/quản trị hệ thống, mật khẩu hiện
  trên trang đăng nhập;
- nhóm, dự án và chân dung khách;
- tài liệu RAG lấy từ `mock-documents/`;
- phiên luyện, điểm, hàng đợi duyệt và chứng nhận mẫu.

### 2.3. Kiểm `Origin` sau reverse proxy (đã kiểm chứng)

Các route POST (`project-documents`, `admin-documents`, …) so sánh header `Origin` với
`new URL(request.url).origin`. Khi chạy `next start` không có `-H`, Next dựng `request.url` là
`<X-Forwarded-Proto>://localhost:<PORT>` và **bỏ qua header Host**. Đã thử với `next start`:

| Request (Host: `app.example.com`, `X-Forwarded-Proto: https`) | Kết quả |
|---|---|
| `Origin: https://app.example.com` (trình duyệt thật) | 403 «Nguồn yêu cầu không hợp lệ» |
| `Origin: https://localhost:3999` (khớp `PORT`) | 401 (đã qua bước kiểm Origin, chỉ thiếu đăng nhập) |
| `Origin: https://evil.example` | 403 |

Nếu không xử lý, **mọi lần tải tài liệu lên sẽ bị 403**. Cách tạm thời, không phải sửa code:
Caddyfile (mục 5.2) đổi `Origin` thành `https://localhost:3000` **chỉ khi** request tới `/api/*` và
`Origin` đúng là domain của mình. Request từ site khác vẫn giữ nguyên `Origin` nên vẫn bị chặn.
Cách sửa đúng là kiểm Origin theo `X-Forwarded-Host`/`Host` trong một helper dùng chung cho 7 route.
Đó là thay đổi code và cần làm riêng.

Cách tạm này phụ thuộc vào việc `next start` **không** có `-H` và chạy ở `PORT=3000` (xem Dockerfile
mục 5.4). Đổi một trong hai thì phải sửa Caddyfile theo.

### 2.4. Một VM là một điểm lỗi duy nhất

VM chết thì hệ thống ngừng tới khi VM khởi động lại; các container có `restart: unless-stopped` nên
tự bật lại. Mỗi lần deploy gián đoạn khoảng 1 phút, chủ yếu do backend nạp torch/silero. Mọi trạng
thái trong bộ nhớ của backend bị mất khi container khởi động lại.

---

## 3. Chuẩn bị

- Google Cloud SDK (`gcloud --version`), Git Bash.
- Tài khoản Google có quyền **Owner** trên project GCP, project đã gắn billing.
- Một **domain** (hoặc subdomain) để trỏ về VM. Bắt buộc phải có HTTPS vì cookie phiên đặt `secure`
  ở production (`src/frontend/app/actions/auth.ts`); truy cập bằng `http://IP` sẽ không đăng nhập được.
  Chưa có domain thì dùng tạm `<IP-gạch-ngang>.sslip.io` (mục 4.5).
- Quyền admin repo `AI20K-Build-Phase-Cohort-4/P-048` để thêm Variables và Environment cho GitHub Actions.

```bash
gcloud auth login
gcloud projects create dealmind-prod --name="DealMind"      # bỏ qua nếu đã có project
gcloud billing projects link dealmind-prod --billing-account=XXXXXX-XXXXXX-XXXXXX
```

Biến dùng cho mọi lệnh ở mục 4 và 6. Dán vào Git Bash mỗi khi mở terminal mới:

```bash
export PROJECT_ID=dealmind-prod
export REGION=asia-southeast1
export ZONE=asia-southeast1-b
export VM=dealmind-vm
export VM_SA="dealmind-vm@$PROJECT_ID.iam.gserviceaccount.com"
export DEPLOY_SA="github-deployer@$PROJECT_ID.iam.gserviceaccount.com"
export GITHUB_REPO="AI20K-Build-Phase-Cohort-4/P-048"
export MSYS_NO_PATHCONV=1          # Git Bash không đổi /path thành C:/Program Files/Git/...
gcloud config set project "$PROJECT_ID"
gcloud config set compute/zone "$ZONE"
```

---

## 4. Dựng hạ tầng GCP (làm một lần)

### 4.1. Bật API

```bash
gcloud services enable compute.googleapis.com iap.googleapis.com oslogin.googleapis.com \
  iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com
```

Không cần container registry: image được build ngay trên VM (mục 5.3).

### 4.2. Service account của VM

VM chỉ cần ghi log:

```bash
gcloud iam service-accounts create dealmind-vm --display-name="DealMind VM"
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$VM_SA" --role="roles/logging.logWriter" >/dev/null
```

### 4.3. Mạng và firewall

Chỉ mở 80/443 ra Internet. SSH chỉ cho dải IP của IAP (`35.235.240.0/20`), nên `gcloud compute ssh`
vẫn dùng được còn cổng 22 không lộ ra ngoài.

```bash
gcloud compute networks create dealmind-vpc --subnet-mode=custom
gcloud compute networks subnets create dealmind-subnet \
  --network=dealmind-vpc --region="$REGION" --range=10.10.0.0/24

gcloud compute firewall-rules create dealmind-allow-web \
  --network=dealmind-vpc --direction=INGRESS --action=ALLOW \
  --rules=tcp:80,tcp:443 --source-ranges=0.0.0.0/0 --target-tags=dealmind-web

gcloud compute firewall-rules create dealmind-allow-iap-ssh \
  --network=dealmind-vpc --direction=INGRESS --action=ALLOW \
  --rules=tcp:22 --source-ranges=35.235.240.0/20 --target-tags=dealmind-web
```

Muốn SSH thẳng từ MobaXterm mà không qua IAP, thêm một rule mở cổng 22 cho **riêng IP của mình**.
Cách làm ở mục 6.5, cách B.

### 4.4. IP tĩnh và VM

```bash
gcloud compute addresses create dealmind-ip --region="$REGION"
gcloud compute addresses describe dealmind-ip --region="$REGION" --format='value(address)'

gcloud compute instances create "$VM" \
  --machine-type=e2-medium \
  --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
  --boot-disk-size=30GB --boot-disk-type=pd-balanced \
  --network=dealmind-vpc --subnet=dealmind-subnet \
  --address=dealmind-ip --tags=dealmind-web \
  --service-account="$VM_SA" --scopes=cloud-platform \
  --metadata=enable-oslogin=TRUE \
  --shielded-secure-boot --shielded-vtpm --shielded-integrity-monitoring
```

Về cỡ VM:

- **`e2-medium` (4 GB) là mức nhỏ nhất nên dùng.** RAM ước tính: backend (torch, silero) ~1,5 GB,
  Postgres, MinIO, frontend, Caddy ~0,7 GB, cộng hệ điều hành. Embedding gọi OpenAI nên không tốn RAM
  trên VM. Mục 6.1 thêm 4 GB swap để không bị kill khi tải nặng.
- `e2-small` (2 GB) quá sát: dễ bị kill khi backend nạp torch.
- Nếu thấy `OOMKilled` trong `docker compose ps -a` hoặc VM chậm do swap nhiều, đổi lên `e2-standard-2`
  (8 GB): tắt VM → `gcloud compute instances set-machine-type "$VM" --machine-type=e2-standard-2` →
  bật lại.
- Image được build ngay trên VM. Lần đầu mất khoảng 5–10 phút (tải torch CPU, `npm ci`,
  `next build`). Các lần sau Docker dùng cache, chỉ build lại phần mã đổi. Lúc `next build` cần thêm
  ~1–1,5 GB RAM, nên swap ở mục 6.1 là bắt buộc với `e2-medium`.

### 4.5. Trỏ domain

Tạo bản ghi **A** cho domain (ví dụ `app.example.com`) trỏ về IP tĩnh ở bước 4.4, **trước** khi chạy
Caddy để Caddy xin chứng chỉ được ngay.

Muốn chạy thêm một domain thứ hai cùng lúc (ví dụ domain cũ và domain theo quy ước tên của BTC),
tạo bản ghi **A** cho domain đó trỏ về cùng IP rồi đặt `DOMAIN_ALIAS` trong `/opt/dealmind/.env`
(mục 12.3). Caddy xin chứng chỉ và phục vụ cả hai như nhau. `DOMAIN` vẫn là domain chính: script
deploy và `APP_URL` kiểm tra `/api/ready` theo domain này.

Muốn xem log qua web (mục 9.1), tạo thêm bản ghi **A** cho subdomain log (ví dụ
`logs.app.example.com`) trỏ về cùng IP.

Chưa có domain thì dùng `sslip.io`: IP `34.87.10.20` → domain `34-87-10-20.sslip.io`, tự trỏ về IP đó,
không cần cấu hình DNS. Chỉ nên dùng cho demo.

### 4.6. Snapshot đĩa hằng ngày

```bash
gcloud compute resource-policies create snapshot-schedule dealmind-daily \
  --region="$REGION" --daily-schedule --start-time=19:00 \
  --max-retention-days=7 --on-source-disk-delete=keep-auto-snapshots
gcloud compute disks add-resource-policies "$VM" --resource-policies=dealmind-daily
```

19:00 UTC tương ứng 02:00 giờ Việt Nam. Snapshot chứa mọi volume Docker (Postgres, MinIO, `/app/data`).
Mục 6.4 thêm `pg_dump` để có bản backup DB khôi phục được độc lập.

### 4.7. Service account cho GitHub Actions + Workload Identity Federation

GitHub Actions đăng nhập bằng OIDC, **không tạo và không lưu file key JSON**. Deployer chỉ cần SSH
vào VM qua IAP bằng OS Login (có sudo) để chép mã nguồn và chạy `deploy.sh`.

```bash
gcloud iam service-accounts create github-deployer --display-name="GitHub Actions deployer"

for r in roles/compute.osAdminLogin roles/compute.viewer roles/iap.tunnelResourceAccessor; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$DEPLOY_SA" --role="$r" >/dev/null
done

# OS Login vào VM chạy bằng service account khác phải được "act as" SA đó
gcloud iam service-accounts add-iam-policy-binding "$VM_SA" \
  --member="serviceAccount:$DEPLOY_SA" --role="roles/iam.serviceAccountUser"

PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"

gcloud iam workload-identity-pools create github --location=global --display-name="GitHub Actions"

gcloud iam workload-identity-pools providers create-oidc github-oidc \
  --location=global --workload-identity-pool=github \
  --issuer-uri="https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
  --attribute-condition="assertion.repository == '$GITHUB_REPO'"

gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_SA" \
  --role="roles/iam.workloadIdentityUser" \
  --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/$GITHUB_REPO"

# Giá trị cho GitHub Variable GCP_WIF_PROVIDER
gcloud iam workload-identity-pools providers describe github-oidc \
  --location=global --workload-identity-pool=github --format='value(name)'
```

---

## 5. File deploy trong repo

Các file sau đã có sẵn trong repo; không phải sửa code ứng dụng. `docker-compose.yml` ở gốc repo vẫn
dành cho dev và giữ nguyên.

| File | Vai trò |
|---|---|
| [deploy/vm/docker-compose.yml](../deploy/vm/docker-compose.yml) | Stack production trên VM (mục 5.1) |
| [deploy/vm/caddy/Caddyfile](../deploy/vm/caddy/Caddyfile) | HTTPS + reverse proxy (mục 5.2) |
| [deploy/vm/deploy.sh](../deploy/vm/deploy.sh) | Chạy trên VM: giải nén mã nguồn, build image, migrate, khởi động lại (mục 5.3) |
| [deploy/vm/deploy-git.sh](../../deploy/vm/deploy-git.sh) | Deploy tay khi CI/CD chưa chạy: VM kéo code từ GitHub, backup dữ liệu rồi gọi `deploy.sh` ([deploy-manual.md](deploy-manual.md)) |
| [src/frontend/Dockerfile](../src/frontend/Dockerfile), [.dockerignore](../src/frontend/.dockerignore) | Image frontend (mục 5.4, 5.5) |
| [.github/workflows/ci.yml](../.github/workflows/ci.yml), [deploy-vm.yml](../.github/workflows/deploy-vm.yml) | CI/CD (mục 8) |

`Dockerfile` của backend ở gốc repo dùng được nguyên trạng: user `appuser`, cổng 8000,
`PYTHONPATH=/app:/app/src`, có `alembic.ini`, `web/`, `kaggle/`.

### 5.1. `deploy/vm/docker-compose.yml`

Nội dung: [deploy/vm/docker-compose.yml](../deploy/vm/docker-compose.yml).

- Migration `20260930_0001_rag_baseline` tự chạy `CREATE EXTENSION vector`. `POSTGRES_USER` là
  superuser nên không cần `docker/postgres/init.sql`.
- Backend tự tạo bucket `dealmind` trong MinIO khi khởi động.

### 5.2. `deploy/vm/caddy/Caddyfile`

Nội dung: [deploy/vm/caddy/Caddyfile](../deploy/vm/caddy/Caddyfile).

Caddy tự xin và gia hạn chứng chỉ Let's Encrypt cho `{$DOMAIN}`. Đăng nhập dùng Server Action:
Next so Origin với header Host (Caddy chuyển nguyên Host) nên không cần đổi gì, nhưng phần này chưa
thử sau proxy. Nếu đăng nhập lỗi, xem mục 10.

Khối thứ hai phục vụ trang xem log Dozzle ở `{$LOGS_DOMAIN}`, bắt buộc basic auth (mục 9.1). Chưa đặt
`LOGS_*` trong `.env` thì compose dùng `logs.localhost` và một hash khóa kín, nên trang log không mở
ra Internet và không ai đăng nhập được.

### 5.3. `deploy/vm/deploy.sh`

Nội dung: [deploy/vm/deploy.sh](../deploy/vm/deploy.sh).

- Migration chạy khi backend cũ còn đang chạy, nên migration phải tương thích ngược: thêm cột/bảng
  trước, xóa ở lần deploy sau.

### 5.4. `src/frontend/Dockerfile`

Nội dung: [src/frontend/Dockerfile](../src/frontend/Dockerfile).

### 5.5. `src/frontend/.dockerignore`

Nội dung: [src/frontend/.dockerignore](../src/frontend/.dockerignore).

Phải loại `.next-dev`. Nếu thư mục này còn type của trang đã bị xóa, `next build` sẽ lỗi
`Cannot find module '../../app/(app)/admin/cong-ty/[company]/page.js'`. Lỗi này đã gặp khi build ở máy dev.

---

## 6. Cài đặt VM (làm một lần)

SSH vào VM qua IAP rồi chuyển sang root:

```bash
gcloud compute ssh "$VM" --tunnel-through-iap
sudo -i
```

**Mọi lệnh trong mục 6 chạy trên VM, bằng root.**

### 6.1. Swap 4 GB

```bash
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
sysctl -w vm.swappiness=10 && echo 'vm.swappiness=10' > /etc/sysctl.d/99-swappiness.conf
```

### 6.2. Docker Engine + Compose plugin

Theo kho apt chính thức của Docker:

```bash
apt-get update && apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update && apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
docker compose version
```

### 6.3. Thư mục và file cấu hình bí mật

Hai file này chỉ nằm trên VM (`chmod 600`), **không bao giờ commit**. Thay `DOMAIN` cho đúng.
Mã nguồn sẽ được `deploy.sh` giải nén vào `/opt/dealmind/app` ở mỗi lần deploy.

```bash
mkdir -p /opt/dealmind/caddy /opt/dealmind/backups && cd /opt/dealmind

cat > .env <<EOF
TAG=chua-deploy
DOMAIN=app.example.com
POSTGRES_USER=dealmind
POSTGRES_DB=dealmind
POSTGRES_PASSWORD=$(openssl rand -hex 24)
MINIO_ROOT_USER=dealmind
MINIO_ROOT_PASSWORD=$(openssl rand -hex 24)
AUTH_SECRET=$(openssl rand -hex 32)
EOF

cat > backend.env <<'EOF'
APP_ENV=production
LOG_LEVEL=INFO
AUTH_SESSION_HOURS=8
LLM_PROVIDER=openai
# BẮT BUỘC. Với LLM_PROVIDER=openai, OpenAI lo cả: LLM kịch bản/phòng luyện/chấm điểm,
# embedding RAG (text-embedding-3-small), fact-check và giọng đọc của khách (TTS)
OPENAI_API_KEY=
# Tùy chọn: chỉ dùng khi không có OPENAI_API_KEY, hoặc khi đặt LLM_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
# Map tenant -> khóa fact-check (mỗi khóa >= 32 ký tự, không trùng); chưa dùng thì để {}
FACT_CHECK_API_KEYS={}
LANGCHAIN_TRACING_V2=false

# ---- Phòng gọi: nhận giọng nói bằng ElevenLabs Scribe (cloud, không cần GPU) ----
# ElevenLabs → Developers → API keys; khóa phải bật quyền «Speech to Text»
ELEVENLABS_API_KEY=
EOF

chmod 600 .env backend.env
nano backend.env      # điền OPENAI_API_KEY (bắt buộc), ELEVENLABS_API_KEY nếu demo phòng gọi
```

Tùy chọn, mở trang xem log qua web (mục 9.1). Domain log phải trỏ về IP tĩnh (mục 4.5). Hash ghi dạng
base64 vì hash bcrypt gốc có ký tự `$`, Compose sẽ hiểu nhầm là biến:

```bash
LOGS_PASSWORD="$(openssl rand -base64 18)"; echo "Mật khẩu trang log: $LOGS_PASSWORD"   # lưu lại
cat >> .env <<EOF
LOGS_DOMAIN=logs.app.example.com
LOGS_USER=admin
LOGS_PASSWORD_HASH=$(docker run --rm caddy:2 caddy hash-password --plaintext "$LOGS_PASSWORD" | tr -d '\n' | base64 -w0)
EOF
```

Danh sách đầy đủ mọi biến (biến nào đặt ở đâu, bắt buộc hay tùy chọn, biến nào không đưa lên VM) nằm
ở **mục 12**.

- Không đặt `DATABASE_URL`, `MINIO_*` trong `backend.env`: compose tự dựng các biến này từ `.env`
  (mục 5.1).
- Phòng gọi chỉ cần `ELEVENLABS_API_KEY`. Không có khóa này thì phòng gọi vẫn mở
  nhưng nút bắt đầu bị khóa với lý do «dịch vụ giọng nói chưa sẵn sàng». Phòng luyện chat, xưởng
  kịch bản và fact-check không cần dịch vụ giọng nói.
- Camera phân tích bằng MediaPipe trong trình duyệt qua HTTPS; model/WASM được đóng gói
  cùng frontend, không cần khóa hoặc GPU bên ngoài. Xem `docs/VISION_MEDIAPIPE.md`.
- Đổi `POSTGRES_PASSWORD` sau khi DB đã được tạo **không** làm đổi mật khẩu trong Postgres. Muốn đổi
  phải chạy `ALTER USER` trong DB trước.
- `MINIO_ROOT_PASSWORD` cũng vậy: MinIO lưu thông tin root trong volume ở lần chạy đầu.

### 6.4. Backup đã kiểm chứng hằng đêm

```bash
# Sau lần deploy thành công, deploy.sh cài helper và cron từ source đã kiểm tra.
cat /etc/cron.d/dealmind-backup
bash /opt/dealmind/deploy-git.sh --backup-only
tail -n 30 /var/log/dealmind-backup.log
```

Cron `deploy/vm/dealmind-backup.cron` chạy 19:30 UTC (02:30 Việt Nam/Bangkok),
dùng cùng helper với deploy tay, giữ 5 bộ đã kiểm chứng. DB chỉ được rename từ
`.partial` sau khi pg_dump thành công, file không rỗng và pg_restore --list đọc
được; archive MinIO/backend_data cũng được kiểm tra trước rename. File mới 0600,
mutex ngăn hai backup chồng nhau; lỗi lưu tại `/var/log/dealmind-backup.log`.
Dump rỗng không được công nhận hoặc làm xóa các bản tốt trước đó.

Muốn có bản backup nằm ngoài VM, cấu hình bucket GCS và quyền ghi riêng cho
`$VM_SA`; chỉ tải bộ đã kiểm chứng lên bucket. Chưa có sao lưu ngoài VM được
xác minh trong đợt nghiệm thu này.

Thoát VM (`exit` hai lần) rồi quay lại máy mình.

### 6.5. SSH bằng MobaXterm từ máy cá nhân

**Mục này chạy trên máy mình (Git Bash), không chạy trên VM.**

VM bật OS Login (`enable-oslogin=TRUE`), nên khóa SSH phải đăng ký vào **tài khoản Google** bằng
`gcloud`. Thêm khóa vào metadata VM hay `~/.ssh/authorized_keys` sẽ không có tác dụng. VM không cho
đăng nhập bằng mật khẩu.

**Bước 1: tạo khóa riêng cho VM và đăng ký với OS Login** (làm một lần trên mỗi máy):

```bash
ssh-keygen -t ed25519 -f ~/.ssh/dealmind_vm -C "dealmind-vm"     # đặt passphrase khi được hỏi
gcloud compute os-login ssh-keys add --key-file="$HOME/.ssh/dealmind_vm.pub"

# Username Linux mà OS Login cấp cho tài khoản Google của mình (dạng ten_gmail_com)
gcloud compute os-login describe-profile --format='value(posixAccounts[0].username)'
```

Khóa riêng nằm ở `C:\Users\<user-windows>\.ssh\dealmind_vm`. MobaXterm đọc trực tiếp được khóa
OpenSSH này, không phải chuyển sang `.ppk`.

**Bước 2: chọn một trong hai cách kết nối.**

| | A. Qua tunnel IAP (khuyên dùng) | B. Mở cổng 22 cho IP của mình |
|---|---|---|
| Cổng 22 trên Internet | Vẫn đóng | Chỉ mở cho 1 IP |
| Mỗi lần SSH | Phải chạy lệnh mở tunnel trước | Mở MobaXterm là vào được |
| IP nhà/4G đổi | Không ảnh hưởng | Phải cập nhật lại rule |

**Cách A: MobaXterm qua tunnel IAP.** Mở tunnel trong Git Bash và để cửa sổ đó chạy suốt phiên SSH:

```bash
gcloud compute start-iap-tunnel dealmind-vm 22 \
  --local-host-port=localhost:2222 --zone=asia-southeast1-b
# Thấy "Listening on port [2222]" là được; Ctrl+C để đóng tunnel
```

Trong MobaXterm, mở *Session → SSH* và điền:

- *Remote host*: `localhost`; *Port*: `2222`.
- *Specify username*: username ở bước 1.
- *Advanced SSH settings → Use private key*: chọn file `dealmind_vm`.

**Cách B: SSH thẳng tới IP tĩnh.** Mở cổng 22 cho riêng IP công khai hiện tại của mình:

```bash
MY_IP="$(curl -s https://api.ipify.org)"
gcloud compute firewall-rules create dealmind-allow-admin-ssh \
  --network=dealmind-vpc --direction=INGRESS --action=ALLOW \
  --rules=tcp:22 --source-ranges="$MY_IP/32" --target-tags=dealmind-web

# Khi IP đổi (mạng nhà cấp lại IP, đổi sang 4G, ra quán...):
gcloud compute firewall-rules update dealmind-allow-admin-ssh \
  --source-ranges="$(curl -s https://api.ipify.org)/32"
```

Trong MobaXterm, mở *Session → SSH* và điền:

- *Remote host*: IP tĩnh ở mục 4.4; *Port*: `22`.
- *Specify username* và *Use private key*: giống cách A.

**Không** đặt `--source-ranges=0.0.0.0/0` cho cổng 22.

Sau khi vào được VM:

- Tài khoản OS Login có quyền sudo nhờ vai trò `compute.osAdminLogin` (Owner đã có sẵn). Chạy
  `sudo -i`, rồi `cd /opt/dealmind` như các mục khác.
- Thanh SFTP bên trái MobaXterm dùng để kéo file `backups/*.dump` về máy. Thư mục
  `/opt/dealmind` thuộc root, nên trước khi tải phải copy file sang thư mục home.

**Cấp quyền SSH cho thành viên khác.** Mỗi người tự làm bước 1 trên máy mình. Owner cấp cho họ:

```bash
EMAIL=thanh-vien@example.com
for r in roles/compute.osAdminLogin roles/iap.tunnelResourceAccessor roles/compute.viewer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="user:$EMAIL" --role="$r" >/dev/null
done
gcloud iam service-accounts add-iam-policy-binding "$VM_SA" \
  --member="user:$EMAIL" --role="roles/iam.serviceAccountUser"
```

- Dùng `roles/compute.osLogin` thay cho `osAdminLogin` nếu người đó không cần sudo.
- Thu hồi quyền bằng `remove-iam-policy-binding` với cùng vai trò.

---

## 7. Deploy lần đầu và nạp dữ liệu demo

### 7.1. Cấu hình GitHub

**Settings → Secrets and variables → Actions → Variables** (là Variables, không phải Secrets):

| Variable | Giá trị |
|---|---|
| `GCP_PROJECT_ID` | `dealmind-prod` |
| `GCP_ZONE` | `asia-southeast1-b` |
| `GCP_VM` | `dealmind-vm` |
| `GCP_WIF_PROVIDER` | output lệnh cuối mục 4.7, dạng `projects/123.../locations/global/workloadIdentityPools/github/providers/github-oidc` |
| `GCP_DEPLOY_SA` | `github-deployer@dealmind-prod.iam.gserviceaccount.com` |
| `APP_URL` | `https://app.example.com` |

**Settings → Environments → New environment `production`:**

- *Deployment branches*: chỉ `main`.
- Nên bật *Required reviewers*: một người phải bấm duyệt trước khi deploy.

### 7.2. Chạy deploy

1. Tạo PR từ `dev` vào `main` và merge. Workflow **Deploy VM** tự chạy (chỉ khi có merge/push vào
   `main`; push lên `dev` chỉ chạy CI).
2. Theo dõi trong tab **Actions**. Bước «Build and deploy on VM» in `[1/5]` … `Đã deploy <sha>`. Lần
   đầu bước này mất khoảng 5–10 phút vì VM build image từ đầu.

**GitHub Actions chưa chạy được** (hết phút, lỗi billing): dùng `deploy-git.sh`, VM tự kéo code
từ GitHub và backup dữ liệu trước khi deploy. Xem [deploy-manual.md](deploy-manual.md).

**Deploy từ máy mình, không qua GitHub** (khi gỡ lỗi, hoặc trước khi cấu hình GitHub). Chạy trong Git
Bash ở thư mục gốc repo, sau khi đã đặt biến ở mục 3:

```bash
TAG="$(git rev-parse HEAD)"
git archive --format=tar.gz -o "dealmind-src-$TAG.tar.gz" HEAD
gcloud compute scp "dealmind-src-$TAG.tar.gz" deploy/vm/deploy.sh "$VM:/tmp/" --tunnel-through-iap
gcloud compute ssh "$VM" --tunnel-through-iap --command "sudo bash /tmp/deploy.sh $TAG /tmp/dealmind-src-$TAG.tar.gz"
rm "dealmind-src-$TAG.tar.gz"
```

`git archive` chỉ lấy những gì **đã commit**, file sửa dở chưa commit không lên VM.

### 7.3. Nạp dữ liệu demo

Chạy trên VM (`gcloud compute ssh "$VM" --tunnel-through-iap` hoặc MobaXterm, rồi `sudo -i`):

```bash
cd /opt/dealmind
docker compose run --rm backend python -m backend.db.seed        # tenant DEMO + 4 tài khoản demo
docker compose run --rm backend python -m backend.db.demo_seed   # nhóm, dự án, tài liệu RAG, phiên luyện mẫu...
```

- Cả hai lệnh chạy lại nhiều lần cũng không tạo trùng.
- `demo_seed` gọi OpenAI để embedding tài liệu trong `mock-documents/`, nên `OPENAI_API_KEY` phải
  đúng. Lệnh mất vài phút.
- Nếu lỗi ở bước ingest, chạy `... demo_seed --skip-ingest` để có các dữ liệu còn lại, rồi xem log.

Tài khoản demo hiện ngay trên `https://<domain>/login`:

| Vai trò | Email | Dùng để demo |
|---|---|---|
| Sale | `trainee@dealmind.vn` | Phòng luyện chat, phòng gọi, fact-check, tiến độ |
| Trưởng nhóm | `lead@dealmind.vn` | Tài liệu, xưởng kịch bản, giao bài, duyệt điểm |
| Quản trị công ty | `quantri@dealmind.vn` | Khu `/cong-ty`: tài khoản, nhóm, dự án, kho tài liệu, chân dung khách, rubric, cấu hình của công ty DEMO |
| Quản trị hệ thống | `admin@dealmind.vn` | Khu `/admin`: tạo/khóa công ty và cấp tài khoản quản trị cho từng công ty; không xem dữ liệu nội bộ |

`demo_seed` tạo dữ liệu bằng chính tài khoản `quantri@dealmind.vn`, nên phải chạy `seed` trước.

**Luồng gợi ý khi demo:**

1. (Multi-tenant) Quản trị hệ thống tạo thêm một công ty kèm tài khoản quản trị ở `/admin/cong-ty`;
   quản trị công ty đó đăng nhập, chỉ thấy dữ liệu công ty mình và tự cấp tài khoản lead/sale.
2. Lead nạp hoặc xem tài liệu ở `/lead/tai-lieu`.
3. Lead dựng kịch bản ở xưởng, công bố rồi giao bài cho sale.
4. Sale luyện trong phòng chat hoặc phòng gọi; phát ngôn sai thông tin bị fact-check gắn bằng chứng.
5. Lead vào hàng đợi duyệt, sửa điểm và gửi góp ý.
6. Sale xem báo cáo và góp ý.

---

## 8. CI/CD với GitHub Actions

### 8.1. Hai workflow

| Workflow | Khi nào chạy | Làm gì |
|---|---|---|
| [ci.yml](../.github/workflows/ci.yml) | Push `dev`, PR vào `main`/`dev`, và được `deploy-vm.yml` gọi lại | Backend: ruff, `alembic upgrade head` + `alembic check` trên Postgres/pgvector thật, pytest. Frontend: typecheck + `next build` |
| [deploy-vm.yml](../.github/workflows/deploy-vm.yml) | **Chỉ khi merge (push) vào `main`** | Gọi `ci.yml`; qua thì nén mã nguồn bằng `git archive`, chép lên VM qua IAP, VM chạy `deploy.sh` (build image tại chỗ, migrate, khởi động lại), smoke test |

Job `deploy` chỉ chạy khi đã đặt Variable `GCP_PROJECT_ID`. Repo chưa dựng hạ tầng thì push `main` chỉ
chạy CI, không báo đỏ vì thiếu cấu hình GCP.


Luồng chạy:

```text
push main ─▶ ci.yml: ruff · alembic upgrade + check (Postgres thật) · pytest · tsc · next build
                │ đạt
                ▼
             deploy [environment: production, có thể cần người duyệt]
                ├─ WIF ─▶ git archive <sha> → scp lên VM (qua IAP)
                ├─ ssh: deploy.sh <sha> → build image trên VM → migrate → up -d
                └─ smoke test https://<domain>/api/ping
```

Ghi chú:

- Lần chạy đầu, `gcloud compute ssh` tự tạo SSH key cho service account và đăng ký qua OS Login. Không
  cần lưu SSH key trong GitHub.
- Test cần MinIO thật sẽ tự `skip` (xem `tests/test_services/test_storage.py`).
- Bộ test Node của frontend (`node --test tests/*.mjs`) chưa đưa vào CI vì đang có 4 test fail sẵn
  (xem `docs/STATUS.md`). Sửa xong thì thêm bước đó vào job `frontend` của `ci.yml`.

### 8.2. Thứ tự setup CI/CD

1. Dựng hạ tầng (mục 4) và cài VM (mục 6).
2. Đặt Variables và Environment `production` trên GitHub (mục 7.1).
3. Bật branch protection cho `main`: *Settings → Branches → Add rule* (`main`). Chọn *Require a pull
   request before merging* và *Require status checks to pass* với `backend`, `frontend`. Khi đó không
   ai push thẳng được vào `main`, mọi lần deploy đều đi qua PR đã qua CI.
4. Merge PR `dev` → `main`. Lần đầu VM build image từ đầu rồi deploy; sau đó nạp dữ liệu demo (mục 7.3).
5. Từ đó, mỗi lần merge vào `main` là tự deploy. Push lên `dev` chỉ chạy CI.

---

## 9. Vận hành

Các lệnh dưới đây chạy trên VM (`gcloud compute ssh "$VM" --tunnel-through-iap`, `sudo -i`,
`cd /opt/dealmind`).

### 9.1. Trạng thái và log

```bash
docker compose ps
docker compose logs -f --tail=100 backend
docker compose logs --tail=100 caddy frontend
docker stats --no-stream            # RAM/CPU từng container
free -h && df -h /
```

**Xem log qua web:** mở `https://<LOGS_DOMAIN>`, đăng nhập bằng `LOGS_USER` và mật khẩu đã đặt ở
mục 6.3. Dozzle hiện log trực tiếp của mọi container, có ô tìm kiếm; chỉ đọc, không có nút start/stop.
Đổi mật khẩu: tạo hash mới như mục 6.3, sửa `LOGS_PASSWORD_HASH` trong `.env`, rồi
`docker compose up -d caddy`.

### 9.2. Kiểm tra sau deploy

```bash
curl -s https://app.example.com/api/ping; echo        # {"ok":true,...}
curl -s -o /dev/null -w "%{http_code}\n" http://<IP>:8000/health   # phải lỗi kết nối: backend không mở ra ngoài
docker compose logs backend | grep -E "Object storage unavailable|Document recovery unavailable" || echo "khởi động sạch"
docker compose exec frontend printenv DEALMIND_OPEN_ALL_FEATURES      # phải in 1
```

Sau đó đi một vòng trên giao diện trước buổi demo:

1. Đăng nhập lead, vào `/lead/tai-lieu`, tải lên một file TXT hoặc Markdown nhỏ và lưu. Kết quả đúng:
   không có lỗi «Nguồn yêu cầu không hợp lệ», tài liệu chuyển sang trạng thái đã lập chỉ mục.
2. Mở xưởng kịch bản. Không còn trang «chỉ dùng trong môi trường thử nghiệm».
3. Đăng nhập sale, vào phòng luyện chat, nói một câu sai giá. Phải thấy thẻ fact-check kèm bằng chứng.
4. Thử phòng gọi với micro thật (ElevenLabs). Nếu demo camera: cho phép camera và kiểm báo cáo biểu cảm sau lượt nói.

### 9.3. Rollback

`deploy.sh` giữ lại image của **bản hiện tại và bản ngay trước**, nên quay về bản trước rất nhanh:

```bash
grep '^TAG=' .env                                              # tag đang chạy
docker images | grep dealmind-                                 # các tag còn giữ
sed -i 's/^TAG=.*/TAG=<sha-trước>/' .env && docker compose up -d --wait
```

Muốn về bản cũ hơn thì revert commit trên `main` và merge lại; CI/CD sẽ build và deploy bản đó.

**Không** gọi `deploy.sh <sha-cũ>`: lệnh này chạy `alembic upgrade head` bằng code cũ trên DB đã ở
revision mới và sẽ báo lỗi. Migration không tự rollback. Cần hạ schema thì backup trước, rồi chạy
`docker compose run --rm backend alembic downgrade <revision>`.

### 9.4. Đổi khóa API

```bash
nano backend.env && docker compose up -d backend
```

Khi `env_file` thay đổi, compose tạo lại container backend.

### 9.5. Khôi phục DB từ `pg_dump`

```bash
docker compose stop backend frontend
docker compose exec -T db pg_restore -U dealmind -d dealmind --clean --if-exists < "backups/db-TIMESTAMP-TAG-PID.dump"
docker compose up -d --wait
```

Khôi phục cả VM: tạo đĩa mới từ snapshot (Console → Compute Engine → Snapshots → Create disk), rồi
tạo VM từ đĩa đó với cùng IP tĩnh.

### 9.6. Truy cập DB / MinIO console

```bash
docker compose exec db psql -U dealmind dealmind
```

Mở MinIO console từ máy mình mà không lộ cổng ra Internet:

1. Thêm `ports: ["127.0.0.1:9001:9001"]` vào service `minio` trên VM rồi chạy `docker compose up -d minio`.
2. Trên máy mình, mở tunnel:
   `gcloud compute ssh "$VM" --tunnel-through-iap -- -N -L 9001:localhost:9001`
3. Vào <http://localhost:9001> và đăng nhập bằng `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` trong `.env`.

### 9.7. Cập nhật hệ điều hành

```bash
apt-get update && apt-get upgrade -y
[ -f /var/run/reboot-required ] && reboot          # container tự bật lại sau reboot
```

Nên làm hằng tháng, ngoài giờ dùng. Có thể bật `unattended-upgrades` cho bản vá bảo mật.

### 9.8. Tạm tắt khi không dùng

Tắt VM thì không tốn tiền CPU/RAM, chỉ còn tiền đĩa và IP tĩnh (~6–7 USD/tháng):

```bash
gcloud compute instances stop "$VM"
gcloud compute instances start "$VM"      # container tự chạy lại; IP tĩnh giữ nguyên
```

### 9.9. Chi phí ước tính (asia-southeast1)

Kiểm lại bằng [Pricing Calculator](https://cloud.google.com/products/calculator). Bảng chưa gồm tiền
gọi OpenAI/Gemini.

| Hạng mục | Ước tính/tháng |
|---|---|
| VM `e2-medium` chạy 24/7 | ~30 USD |
| Đĩa 30 GB pd-balanced + snapshot 7 ngày | ~4–5 USD |
| IP tĩnh | ~3–4 USD |
| **Tổng** | **~35–45 USD** |

---

## 10. Xử lý sự cố

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Tải tài liệu báo «Nguồn yêu cầu không hợp lệ» (403) | Caddyfile thiếu đoạn đổi Origin, `DOMAIN` sai, hoặc frontend không chạy ở `localhost:3000` | Xem mục 2.3 và 5.2; kiểm `DOMAIN` trong `.env` khớp domain trên trình duyệt |
| Đăng nhập xong bị đá về `/login` | Truy cập bằng `http://` (cookie `secure`) | Dùng `https://<domain>` |
| Đăng nhập báo lỗi Server Action / Origin | Next không khớp Origin với Host sau proxy | Xem `docker compose logs frontend`; nếu đúng lỗi này thì phải sửa code (cấu hình `serverActions.allowedOrigins`) |
| Caddy không lấy được chứng chỉ | DNS chưa trỏ về IP, hoặc cổng 80/443 bị chặn | `dig +short <domain>` phải ra IP tĩnh; kiểm firewall `dealmind-allow-web` |
| `/api/ping` trả `{"ok":false}` | Backend chưa healthy | `docker compose ps`, `docker compose logs backend` |
| Container bị `OOMKilled`, VM rất chậm | Thiếu RAM | Kiểm swap (`free -h`); nâng lên `e2-standard-2` (mục 4.4) |
| `deploy.sh` dừng ở bước build (`[2/5]`) | Hết RAM khi `next build`, hết đĩa, hoặc lỗi code | Đọc log của bước đó trong GitHub Actions; kiểm `free -h`, `df -h /`; dọn bằng `docker builder prune -f`. Build lỗi thì stack cũ vẫn chạy |
| Deploy không chạy sau khi push | Push vào nhánh khác `main`, hoặc chưa đặt Variable `GCP_PROJECT_ID` (job `deploy` bị bỏ qua) | Chỉ merge vào `main` mới deploy; kiểm mục 7.1 |
| GitHub: `Permission iam.serviceAccounts.getAccessToken denied` | WIF sai tên repo | Tên trong `--attribute-condition` và `principalSet` phải đúng `AI20K-Build-Phase-Cohort-4/P-048` |
| GitHub: `gcloud compute ssh` lỗi `Permission denied (publickey)` hoặc lỗi IAP 4033 | Thiếu `osAdminLogin`, `iap.tunnelResourceAccessor`, `serviceAccountUser` trên VM SA, hoặc thiếu firewall IAP | Kiểm mục 4.3 và 4.7 |
| MobaXterm: `Permission denied (publickey)` | Khóa chưa đăng ký OS Login, sai username, hoặc chọn nhầm file `.pub` | Chạy lại bước 1 mục 6.5; username lấy từ `describe-profile`; chọn file khóa **không** có đuôi `.pub` |
| MobaXterm (cách A): `Connection refused` tới `localhost:2222` | Tunnel IAP chưa mở hoặc đã tắt | Chạy lại `gcloud compute start-iap-tunnel ...` và giữ cửa sổ đó mở |
| MobaXterm (cách B): treo rồi timeout | IP công khai đã đổi | `gcloud compute firewall-rules update dealmind-allow-admin-ssh --source-ranges="$(curl -s https://api.ipify.org)/32"` |
| Phòng luyện/giọng nói/xưởng/fact-check vẫn trả 503 «Cần xác thực thật…» hoặc «chỉ dùng trong môi trường thử nghiệm» | Frontend thiếu `DEALMIND_OPEN_ALL_FEATURES=1`, hoặc image frontend cũ hơn bản có cờ này | Kiểm mục 5.1, `docker compose up -d frontend`; kiểm `TAG` trong `.env` là bản mới |
| Phòng gọi khóa nút bắt đầu, báo dịch vụ giọng nói chưa sẵn sàng | Thiếu hoặc sai `ELEVENLABS_API_KEY` (khóa chưa bật quyền «Speech to Text») | Điền `backend.env` (mục 6.3), `docker compose up -d backend`; kiểm trạng thái: `docker compose exec backend python -c "import urllib.request as u; print(u.urlopen('http://localhost:8000/api/voice/stt/status').read().decode())"` |
| Quản trị hệ thống vào `/cong-ty` bị đưa về `/admin`, hoặc API trả 403 «Quản trị hệ thống không xem dữ liệu nội bộ công ty» | Đúng thiết kế: dữ liệu nội bộ chỉ quản trị công ty xem được | Đăng nhập bằng tài khoản quản trị công ty (`quantri@dealmind.vn` với DEMO) |
| Tài liệu không lập chỉ mục được, lỗi embedding | `OPENAI_API_KEY` sai hoặc hết quota | Sửa `backend.env`, `docker compose up -d backend`, thử lại tài liệu lỗi trên giao diện |
| Trang log hỏi mật khẩu mãi hoặc trả 401 | Chưa đặt `LOGS_PASSWORD_HASH` (đang dùng hash khóa kín), dán hash bcrypt gốc thay vì base64, hoặc chưa tạo lại Caddy sau khi sửa `.env` | Tạo hash theo mục 6.3, `docker compose up -d caddy` |
| Hết đĩa | Image cũ, log | `docker system prune -af` (không xóa volume), kiểm `df -h` |
| Lỗi đường dẫn kiểu `C:/Program Files/Git/...` khi chạy gcloud ở máy | Git Bash đổi đường dẫn | `export MSYS_NO_PATHCONV=1` |

---

## 11. Dọn sạch

```bash
gcloud projects delete "$PROJECT_ID"         # cách chắc chắn nhất, xóa mọi thứ
```

Hoặc xóa từng phần (giữ lại project):

```bash
gcloud compute instances delete "$VM" --quiet
gcloud compute addresses delete dealmind-ip --region="$REGION" --quiet
gcloud compute resource-policies delete dealmind-daily --region="$REGION" --quiet
gcloud compute firewall-rules delete dealmind-allow-web dealmind-allow-iap-ssh --quiet
gcloud compute firewall-rules delete dealmind-allow-admin-ssh --quiet    # nếu đã tạo ở mục 6.5
gcloud compute networks subnets delete dealmind-subnet --region="$REGION" --quiet
gcloud compute networks delete dealmind-vpc --quiet
```

---

## 12. Phụ lục: toàn bộ biến môi trường

Có năm nơi đặt biến. Không nơi nào cần GitHub **Secrets**: khóa API chỉ nằm trên VM.

| Nơi đặt | Ai đọc | Mục |
|---|---|---|
| Git Bash trên máy mình | Lệnh `gcloud` khi dựng hạ tầng / deploy tay | 3 |
| GitHub → Variables | Workflow `deploy-vm.yml` | 7.1 |
| `/opt/dealmind/.env` trên VM | Docker Compose (thay `${...}` trong `docker-compose.yml`) | 6.3 |
| `docker-compose.yml` (đã viết sẵn) | Container frontend/backend | 5.1 |
| `/opt/dealmind/backend.env` trên VM | Container backend (`src/config.py`) | 6.3 |

### 12.1. Máy mình (Git Bash)

| Biến | Ví dụ | Ghi chú |
|---|---|---|
| `PROJECT_ID` | `dealmind-prod` | ID project GCP |
| `REGION` / `ZONE` | `asia-southeast1` / `asia-southeast1-b` | Singapore, gần Việt Nam nhất |
| `VM` | `dealmind-vm` | Tên VM |
| `VM_SA`, `DEPLOY_SA` | `dealmind-vm@…`, `github-deployer@…` | Service account của VM và của GitHub Actions |
| `GITHUB_REPO` | `AI20K-Build-Phase-Cohort-4/P-048` | Dùng cho điều kiện Workload Identity |
| `MSYS_NO_PATHCONV` | `1` | Chỉ cần trên Git Bash Windows |

### 12.2. GitHub Variables

| Biến | Bắt buộc | Ví dụ |
|---|---|---|
| `GCP_PROJECT_ID` | Có (thiếu thì job deploy bị bỏ qua) | `dealmind-prod` |
| `GCP_ZONE` | Có | `asia-southeast1-b` |
| `GCP_VM` | Có | `dealmind-vm` |
| `GCP_WIF_PROVIDER` | Có | `projects/123…/locations/global/workloadIdentityPools/github/providers/github-oidc` |
| `GCP_DEPLOY_SA` | Có | `github-deployer@dealmind-prod.iam.gserviceaccount.com` |
| `APP_URL` | Có (smoke test) | `https://app.example.com` |

### 12.3. `/opt/dealmind/.env` trên VM

| Biến | Bắt buộc | Cách đặt | Ghi chú |
|---|---|---|---|
| `TAG` | Có | `deploy.sh` tự ghi | Git SHA của bản đang chạy; sửa tay chỉ khi rollback (mục 9.3) |
| `DOMAIN` | Có | Tay | Domain trỏ về IP tĩnh; Caddy xin chứng chỉ theo tên này |
| `DOMAIN_ALIAS` | Không | Tay | Domain thứ hai trỏ cùng IP (mục 4.5); trống = chỉ dùng `DOMAIN`. Đổi xong chạy `docker compose up -d caddy` |
| `POSTGRES_USER`, `POSTGRES_DB` | Có | `dealmind` | |
| `POSTGRES_PASSWORD` | Có | `openssl rand -hex 24` | **Không đổi sau lần chạy đầu** (Postgres đã lưu) |
| `MINIO_ROOT_USER` | Có | `dealmind` | Cũng là access key backend dùng |
| `MINIO_ROOT_PASSWORD` | Có | `openssl rand -hex 24` | **Không đổi sau lần chạy đầu** (MinIO đã lưu) |
| `AUTH_SECRET` | Có | `openssl rand -hex 32` | Khóa riêng ≥32 ký tự; production từ chối rỗng/ngắn/khóa dev. Đổi thì mọi người bị đăng xuất |
| `LOGS_DOMAIN` | Không | Tay | Domain trang xem log (mục 9.1); mặc định `logs.localhost`, không mở ra Internet |
| `LOGS_USER` | Không | Tay | Tên đăng nhập trang log; mặc định `admin` |
| `LOGS_PASSWORD_HASH` | Khi đặt `LOGS_DOMAIN` | Lệnh ở mục 6.3 | Hash bcrypt dạng base64; mặc định là hash khóa kín |

### 12.4. Compose tự đặt, không cần điền

Từ bản sửa 2026-10-14, healthcheck backend và smoke deploy dùng `/ready` /
`/api/ready`, kiểm revision Alembic và kho object. `/health` và `/api/ping` chỉ
dùng kiểm tiến trình/kết nối, không thay thế readiness. Caddy chuyển riêng POST
`/api/v1/billing/webhook` đến backend để Stripe gửi body có chữ ký; đăng ký event
theo [billing.md](billing.md), không công khai các API backend khác.

Compose có service `maintenance` chạy mỗi giờ với chính sách đã lưu, thuộc profile
`maintenance` và mặc định chưa bật. Sau khi backup/preview được chấp nhận, bật bằng
`docker compose --profile maintenance up -d maintenance`. Công ty
mới mặc định audio 30 ngày, phiên/báo cáo 365 ngày; migration giữ cấu hình hiện
hữu, kể cả null không tự dọn. Trước deploy phải có backup và kiểm tra preview
retention trên môi trường thử. Readiness không chạy xóa dữ liệu hoặc gọi provider
trả phí. Điều kiện ký phát hành: [release-readiness.md](release-readiness.md).

| Container | Biến | Giá trị |
|---|---|---|
| frontend | `BACKEND_URL` | `http://backend:8000` |
| frontend | `AUTH_SECRET` | Lấy từ `.env` |
| frontend | `DEALMIND_OPEN_ALL_FEATURES` | `1`: mở mọi chức năng cho demo (mục 2.1) |
| frontend | `NODE_ENV`, `PORT` | `production`, `3000` (đặt trong Dockerfile) |
| backend | `DATABASE_URL` | Dựng từ `POSTGRES_*` |
| backend | `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `MINIO_BUCKET`, `MINIO_SECURE` | `minio:9000`, `MINIO_ROOT_*`, `dealmind`, `false` |

### 12.5. `/opt/dealmind/backend.env`

Mọi biến backend đọc qua `src/config.py`; thiếu biến nào thì dùng giá trị mặc định trong cột cuối.
Sửa xong chạy `docker compose up -d backend`.

**Cần cho demo:**

| Biến | Bắt buộc | Mặc định | Dùng cho |
|---|---|---|---|
| `OPENAI_API_KEY` | **Có** | — | LLM, embedding RAG, fact-check, TTS (khi `LLM_PROVIDER=openai`) |
| `APP_ENV` | Nên đặt | `development` | Đặt `production`; chỉ hiện ở log và `/health` |
| `LLM_PROVIDER` | Nên đặt | `openai` | `openai` hoặc `gemini` |
| `LOG_LEVEL` | Không | `INFO` | `DEBUG` khi gỡ lỗi |
| `AUTH_SESSION_HOURS` | Không | `8` | Thời hạn phiên đăng nhập |
| `AUTH_DEFAULT_TENANT` | Không | `DEMO` | Tenant mà `backend.db.seed` tạo (kèm 4 tài khoản demo) |
| `FACT_CHECK_API_KEYS` | Không | `{}` | API fact-check nội bộ theo tenant (JSON, mỗi khóa ≥ 32 ký tự); giao diện không cần |

**Gemini (tùy chọn, dự phòng):**

| Biến | Mặc định | Ghi chú |
|---|---|---|
| `GEMINI_API_KEY` | — | Cũng nhận tên `GOOGLE_API_KEY`. Cần khi không có OpenAI hoặc `LLM_PROVIDER=gemini` |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Model fact-check khi dùng Gemini |
| `GEMINI_FALLBACK_MODEL` | `gemini-3.1-flash-lite` | Gọi khi model chính quá tải |
| `TTS_MODEL`, `TTS_VOICE_FEMALE`, `TTS_VOICE_MALE` | `gemini-2.5-flash-preview-tts`, `Kore`, `Charon` | Chỉ dùng khi TTS chạy bằng Gemini |

**Phòng gọi: nhận giọng nói ElevenLabs** (STT chính, không cần GPU):

| Biến | Cần khi | Mặc định | Ghi chú |
|---|---|---|---|
| `ELEVENLABS_API_KEY` | Demo phòng gọi | — | Khóa phải bật quyền «Speech to Text»; tính tiền theo giờ audio |
| `ELEVENLABS_STT_MODEL` | Không | `scribe_v2` | |
| `ELEVENLABS_TIMEOUT_S` | Không | `60` | |

**Tinh chỉnh model và giới hạn** (để trống là dùng mặc định trong code):

| Biến | Mặc định | Ghi chú |
|---|---|---|
| `SCENARIO_EXTRACT_MODEL`, `SCENARIO_BUILD_MODEL`, `SCENARIO_GRADER_MODEL`, `SCENARIO_CUSTOMER_MODEL`, `SCENARIO_ROUTER_MODEL` | Theo nhà cung cấp | Đổi model từng vai; xem `eval/results/llm_cost_report.md` |
| `OPENAI_REASONING_EFFORT` | — | `none`/`low`/`medium`/`high` cho dòng GPT-5.x |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Đổi model thì phải chạy `python -m backend.rag_cli reembed --tenant-id <tenant>` |
| `OPENAI_TTS_MODEL`, `OPENAI_TTS_VOICE_FEMALE`, `OPENAI_TTS_VOICE_MALE` | `tts-1`, `nova`, `alloy` | Giọng khách khi dùng OpenAI TTS |
| `SCENARIO_MAX_TURNS`, `SCENARIO_MAX_REPAIRS`, `SCENARIO_CHUNK_CHARS` | `14`, `2`, `3500` | Giới hạn phiên luyện và dựng kịch bản |
| `MAX_AUDIO_MB` | `20` | Phải ≤ `max_size` trong Caddyfile (25 MB) |
| `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT` | `false` | Bật LangSmith tracing nếu cần |

### 12.6. Biến trong `.env.example` **không** đưa lên VM

| Biến | Lý do |
|---|---|
| `DATABASE_URL`, `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` | Compose tự đặt (12.4) |
| `POSTGRES_PORT`, `MINIO_API_PORT`, `MINIO_CONSOLE_PORT`, `PGADMIN_*` | Chỉ cho dev; VM không mở cổng DB/MinIO, không chạy pgAdmin |
| `CORS_ORIGINS` | Trình duyệt không gọi backend trực tiếp; mọi lời gọi đi qua Next.js |
| `OLLAMA_URL` | Đã bỏ Ollama; embedding gọi OpenAI |
| `AI_LOG_SERVER`, `AI_LOG_API_KEY`, `AI_LOG_DIR` | Hook ghi log AI của khóa học, chỉ dùng trên máy dev |
| `FACT_CHECK_API_KEY`, `FACT_CHECK_BACKEND_URL` (frontend) | Frontend hiện chỉ đọc `BACKEND_URL`; fact-check gọi backend bằng phiên đăng nhập |
| `DEALMIND_DEV_PREVIEW` | Trang xem trước chỉ chạy ở môi trường dev |
| Mọi biến `NEXT_PUBLIC_*` | Không đưa khóa vào biến public của Next.js (`AGENTS.md`) |

Camera/biểu cảm dùng MediaPipe trong trình duyệt, không cần bật Kaggle. Model và WASM
được đóng gói khi build frontend; xem [vision-mediapipe.md](../architecture/vision-mediapipe.md).
