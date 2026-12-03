# Deploy tay lên VM bằng `deploy-git.sh`

Dùng khi GitHub Actions chưa chạy được (ví dụ tổ chức hết phút Actions hoặc lỗi billing). VM tự kéo
code từ GitHub, **backup dữ liệu trước**, rồi build và khởi động lại bằng chính `deploy/vm/deploy.sh`
mà CI/CD dùng. Hạ tầng và cấu hình VM xem [DEPLOY_GCP.md](DEPLOY_GCP.md).

## 1. Script làm gì

Lệnh: `sudo bash /opt/dealmind/repo/deploy/vm/deploy-git.sh [nhánh|commit] [--force]`

| Bước | Việc làm |
|---|---|
| [a] | `git fetch` trong `/opt/dealmind/repo`, lấy commit mới nhất của `origin/main` (hoặc nhánh/commit truyền vào). Đang chạy đúng bản đó thì dừng, không làm gì |
| [b] | Backup vào `/opt/dealmind/backups/`: dump Postgres (rồi thử đọc lại file dump, hỏng thì dừng), nén volume MinIO (file upload) và volume `backend_data` (kho kịch bản). Đĩa trống dưới 3 GB thì dừng |
| [c] | Chạy `deploy.sh` của bản mới: build image, migrate DB, thay container backend/frontend/caddy |
| [d] | In trạng thái container và gọi `https://<DOMAIN>/api/ready` (DB đúng revision, kho object hoạt động) |

**Dữ liệu an toàn thế nào:**

- Script và `deploy.sh` không bao giờ chạy `docker compose down -v`, `docker volume rm` hay
  `prune --volumes`. Volume `postgres_data`, `minio_data`, `backend_data` giữ nguyên qua mọi lần deploy.
- `db` và `minio` không bị dừng: `deploy.sh` chỉ `up -d` lại chúng, mà image không đổi thì giữ nguyên
  container đang chạy.
- Backend/frontend không bị dừng trước khi build. Image mới build xong mới thay container, nên web chỉ
  gián đoạn vài giây. Build lỗi thì stack cũ vẫn chạy.
- Migration DB là bước duy nhất thay đổi dữ liệu. Vì vậy luôn có bản dump ngay trước đó (bước [b]).
- Backup ghi `.partial`, kiểm pg_restore/tar rồi mới rename; file mới chỉ root đọc/ghi.
  Lỗi dừng trước deploy và giữ backup cũ. Deploy CI cũng gọi helper trước migration;
  cron hằng đêm dùng cùng helper. Maintenance mặc định chưa bật, cần chấp nhận preview riêng.

## 2. Cài đặt một lần trên VM

Vào VM (MobaXterm hoặc nút **SSH** trên Console). Gõ `sudo -i` **riêng một dòng** trước, rồi mới dán
các khối bên dưới. Dán chung với `sudo -i` thì các dòng sau bị mất.

```bash
sudo -i
```

**Tạo khóa chỉ đọc (deploy key) để VM kéo được repo private:**

```bash
apt-get install -y git
ssh-keygen -t ed25519 -f /root/.ssh/dealmind_deploy -N "" -C "dealmind-vm-deploy"
cat >> /root/.ssh/config <<'EOF'
Host github.com
  IdentityFile /root/.ssh/dealmind_deploy
  IdentitiesOnly yes
EOF
ssh-keyscan github.com >> /root/.ssh/known_hosts
cat /root/.ssh/dealmind_deploy.pub
```

Copy dòng `ssh-ed25519 ...` vừa in ra. Trên GitHub vào repo **P-048 → Settings → Deploy keys → Add
deploy key**, đặt tên `dealmind-vm`, dán khóa và **không** tick *Allow write access*. Cần quyền admin
repo; không có thì nhờ admin thêm giúp.

**Clone repo:**

```bash
git clone git@github.com:AI20K-Build-Phase-Cohort-4/P-048.git /opt/dealmind/repo
```

Không thêm được deploy key thì dùng token thay thế: GitHub → *Settings → Developer settings →
Fine-grained tokens*, chỉ cấp repo P-048 với quyền *Contents: Read-only*, rồi
`git clone https://<token>@github.com/AI20K-Build-Phase-Cohort-4/P-048.git /opt/dealmind/repo`.
Token nằm trong `/opt/dealmind/repo/.git/config`, chỉ root đọc được.

**Thử backup:**

```bash
bash /opt/dealmind/repo/deploy/vm/deploy-git.sh --backup-only
```

Phải thấy các file `db-...dump`, `minio_data-...tgz`, `backend_data-...tgz` trong danh sách in ra.

## 3. Mỗi lần deploy

1. Đưa code lên nhánh `main` trên GitHub: tạo PR từ `dev` vào `main` rồi merge (hoặc merge ở máy rồi
   `git push origin main`). Script lấy code từ GitHub, không lấy từ máy bạn.
2. Chụp snapshot đĩa (khuyên làm trước lần deploy có migration lớn), chạy trong Git Bash hoặc Cloud
   Shell:

   ```bash
   gcloud compute disks snapshot dealmind-vm --zone=asia-southeast1-b \
     --snapshot-names="predeploy-$(date +%Y%m%d-%H%M)"
   ```

3. Deploy, trên VM:

   ```bash
   sudo bash /opt/dealmind/repo/deploy/vm/deploy-git.sh
   ```

   Hoặc chạy thẳng từ Git Bash ở máy mình, không cần mở SSH:

   ```bash
   gcloud compute ssh dealmind-vm --zone=asia-southeast1-b --tunnel-through-iap \
     --command "sudo bash /opt/dealmind/repo/deploy/vm/deploy-git.sh"
   ```

Kết quả đúng kết thúc bằng `{"ok":true,...}` và `Deployed <sha>: https://<domain>`. Lần đầu build
mất 5–10 phút, các lần sau nhanh hơn nhờ cache.

Biến thể:

| Lệnh | Khi nào |
|---|---|
| `deploy-git.sh dev` | Thử nhánh khác trước khi merge vào `main` |
| `deploy-git.sh <sha>` | Deploy đúng một commit |
| `deploy-git.sh main --force` | Build lại dù đang chạy đúng bản (ví dụ sau khi sửa `.env`) |
| `deploy-git.sh --backup-only` | Chỉ backup, không deploy |

Không dùng `deploy-git.sh <sha-cũ>` để quay về bản cũ (xem mục 5).

## 4. Backup nằm ở đâu

Thư mục `/opt/dealmind/backups/` trên VM, mỗi lần deploy một bộ có cùng nhãn
`<ngày>-<giờ>-<7 ký tự sha đang chạy trước deploy>`:

| File | Nội dung |
|---|---|
| `db-<nhãn>.dump` | Toàn bộ database (`pg_dump -Fc`) |
| `minio_data-<nhãn>.tgz` | File upload trong MinIO |
| `backend_data-<nhãn>.tgz` | `/app/data` của backend (kho xưởng kịch bản) |

- Giữ 5 bộ gần nhất, bộ cũ hơn tự xóa. File `dealmind-YYYY-MM-DD.dump` của cron hằng đêm
  ([DEPLOY_GCP.md](DEPLOY_GCP.md) mục 6.4) không bị đụng tới.
- Backup nằm trên cùng đĩa với VM. Snapshot đĩa (mục 3, bước 2) mới bảo vệ được khi mất cả VM.
- Tải về máy: thanh SFTP của MobaXterm, copy file sang thư mục home trước vì `/opt/dealmind` thuộc root.

## 5. Khôi phục

Chạy trên VM bằng root, trong `/opt/dealmind`. Thay `<nhãn>` bằng nhãn bộ backup muốn dùng
(`ls -lt backups/`).

**Quay về bản code trước** (DB chưa đổi schema): dùng image cũ còn giữ, không build lại.

```bash
grep '^TAG=' .env                 # bản đang chạy
docker images | grep dealmind-    # các bản còn image
sed -i 's/^TAG=.*/TAG=<sha-trước>/' .env && docker compose up -d --wait
```

Nếu bản mới đã chạy migration thì phải khôi phục DB như dưới đây trước rồi mới đổi `TAG`.

**Khôi phục database:**

```bash
docker compose stop backend frontend
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backups/db-<nhãn>.dump
docker compose up -d --wait
```

**Khôi phục file upload (MinIO):**

```bash
docker compose stop backend minio
docker run --rm -v dealmind_minio_data:/data -v /opt/dealmind/backups:/backup alpine:3 \
  sh -c 'find /data -mindepth 1 -delete && tar xzf /backup/minio_data-<nhãn>.tgz -C /data'
docker compose up -d --wait
```

**Khôi phục kho kịch bản (`backend_data`):**

```bash
docker compose stop backend
docker run --rm -v dealmind_backend_data:/data -v /opt/dealmind/backups:/backup alpine:3 \
  sh -c 'find /data -mindepth 1 -delete && tar xzf /backup/backend_data-<nhãn>.tgz -C /data'
docker compose up -d --wait
```

**Mất cả VM:** tạo đĩa từ snapshot (Console → Compute Engine → Snapshots → Create disk), rồi tạo VM từ
đĩa đó với cùng IP tĩnh `dealmind-ip`.

## 6. Sự cố

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `/opt/dealmind/repo not found` | Chưa làm mục 2 | Làm mục 2 |
| `git fetch` báo `Permission denied (publickey)` | Deploy key chưa thêm vào repo, hoặc thiếu `/root/.ssh/config` | Kiểm lại mục 2; thử `ssh -T git@github.com` (phải chào tên repo) |
| `Branch or commit '...' not found on origin` | Gõ sai tên, hoặc commit chưa push lên GitHub | `git -C /opt/dealmind/repo branch -r` để xem nhánh |
| `Already running ..., nothing to deploy` | `main` trên GitHub chưa có commit mới | Merge/push lên `main` trước, hoặc thêm `--force` |
| `Less than 3 GB free disk` | Image và build cache cũ | `docker system prune -f` (không xóa volume), `df -h /`; vẫn thiếu thì xóa bớt file trong `backups/` hoặc tăng đĩa |
| `Database dump is unreadable` | Lỗi khi dump | Script dừng trước khi đụng vào gì. Xem `docker compose logs db` |
| Dừng ở `[2/5]` build | Thiếu RAM/đĩa hoặc lỗi code | Stack cũ vẫn chạy, `TAG` chưa đổi. Sửa code rồi chạy lại |
| Dừng ở `[4/5]` migrate | Migration lỗi | `TAG` trong `.env` đã là bản mới nhưng container vẫn chạy bản cũ. Sửa migration rồi chạy lại; hoặc đặt lại `TAG` cũ (mục 5) để lần `up` sau không lên bản lỗi |
| Ping không trả lời sau deploy | Backend/frontend lỗi khi khởi động | `docker compose logs --tail=100 backend frontend caddy`; quay về bản trước (mục 5) |

## 7. Khi CI/CD chạy lại được

Merge vào `main` lại tự deploy qua GitHub Actions ([DEPLOY_GCP.md](DEPLOY_GCP.md) mục 8). Workflow
không backup trước khi deploy, nên trước lần deploy có migration nên chạy
`deploy-git.sh --backup-only` trên VM. Có thể giữ nguyên `/opt/dealmind/repo` để dùng lúc cần.
