// Hàng đợi offline: lượt gửi lỗi mạng được giữ trong IndexedDB (lưu được Blob audio, localStorage thì không).
const DB_NAME = "salescoach-live";
const STORE = "pending_turns";
const MAX_BACKOFF_MS = 60_000;

const promisify = (request) =>
  new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });

export class OfflineQueue {
  async db() {
    if (!this._db) {
      const request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: "id", autoIncrement: true });
      this._db = promisify(request);
    }
    return this._db;
  }

  async store(mode) {
    return (await this.db()).transaction(STORE, mode).objectStore(STORE);
  }

  async add(item) {
    await promisify((await this.store("readwrite")).add({ ...item, retryCount: 0, nextAttemptAt: 0 }));
  }

  async due(t) {
    const all = await promisify((await this.store("readonly")).getAll());
    return all.filter((item) => item.nextAttemptAt <= t);
  }

  async reschedule(item, t) {
    const backoff = Math.min(2000 * 2 ** (item.retryCount - 1), MAX_BACKOFF_MS);
    await promisify((await this.store("readwrite")).put({ ...item, nextAttemptAt: t + backoff }));
  }

  async remove(id) {
    await promisify((await this.store("readwrite")).delete(id));
  }

  async count() {
    return promisify((await this.store("readonly")).count());
  }
}
