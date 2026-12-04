// Đo khớp khẩu hình DH_live trước/sau khi khóa miệng theo đồng hồ âm thanh — chạy WASM thật trong Node.
//
//   node eval/avatar_lipsync/simulate_lipsync.cjs <thư mục WAV 16 kHz mono> [file kết quả JSON]
//
// DHLiveMini.wasm tiêu thụ đúng một khung âm 40 ms mỗi lần gọi _updateBlendShape (không đọc đồng hồ).
// "Trước": renderer gọi một lần mỗi khung vẽ. "Sau": updateMouth() lấy nguyên văn từ MiniLive2.js.
// Renderer giả lập vẽ đều ở nhiều mức FPS; audio phát đúng thời gian thực và dừng khi hết câu.
// WAV: ffmpeg -i in.mp3 -ar 16000 -ac 1 out.wav (ffmpeg có trong imageio-ffmpeg của backend).
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const zlib = require("zlib");

const DH = path.join(__dirname, "../../src/frontend/public/dh-live/");
const FPS_LEVELS = [25, 20, 18, 15, 12, 8];
const FRAME = 0.04;

function readWav(file) {
  const b = fs.readFileSync(file);
  if (b.toString("ascii", 0, 4) !== "RIFF" || b.readUInt32LE(24) !== 16000 || b.readUInt16LE(22) !== 1) {
    throw new Error(`${file}: cần WAV PCM16 mono 16 kHz`);
  }
  let offset = 12;
  while (b.toString("ascii", offset, offset + 4) !== "data") offset += 8 + b.readUInt32LE(offset + 4);
  const samples = new Float32Array(b.readUInt32LE(offset + 4) / 2);
  for (let i = 0; i < samples.length; i++) samples[i] = b.readInt16LE(offset + 8 + i * 2) / 32768;
  return { bytes: b, samples };
}

// RMS của 40 ms quanh thời điểm t (giây) — độ to tiếng nói tại lúc khung hình hiện ra.
function envelope(samples, t) {
  const a = Math.max(0, Math.round((t - 0.02) * 16000)), z = Math.min(samples.length, Math.round((t + 0.02) * 16000));
  let s = 0;
  for (let i = a; i < z; i++) s += samples[i] * samples[i];
  return z > a ? Math.sqrt(s / (z - a)) : 0;
}

function pearson(x, y) {
  const n = x.length, mx = x.reduce((a, b) => a + b, 0) / n, my = y.reduce((a, b) => a + b, 0) / n;
  let sxy = 0, sx = 0, sy = 0;
  for (let i = 0; i < n; i++) { sxy += (x[i] - mx) * (y[i] - my); sx += (x[i] - mx) ** 2; sy += (y[i] - my) ** 2; }
  return sxy / Math.sqrt(sx * sy);
}

const percentile = (values, p) => { const s = [...values].sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };

async function model() {
  const M = await require(DH + "js/DHLiveMini.js")({ locateFile: f => DH + f, print() {}, printErr() {} });
  const { json_data: _frames, ...setup } = JSON.parse(zlib.gunzipSync(fs.readFileSync(DH + "assets/combined_data.json.gz")).toString());
  const text = JSON.stringify(setup), size = Buffer.byteLength(text) + 1, pointer = M._malloc(size);
  M.stringToUTF8(text, pointer, size);
  if (!M._processJson(pointer)) throw new Error("DH_live từ chối dữ liệu avatar");
  M._free(pointer);
  return M;
}

// Mỗi lần chạy là một tiến trình con với instance WASM mới: trạng thái LSTM/làm mượt không dính từ lần trước,
// và glue Emscripten dùng biến toàn cục `Module` nên không tạo nhiều instance trong cùng tiến trình.
function run(clip, fps, policy) {
  return JSON.parse(execFileSync(process.execPath, [__filename, "--run", clip.file, fps, policy],
    { env: process.env, maxBuffer: 64 << 20 }).toString());
}

async function runInProcess(wav, fps, policy) {
  const M = await model();
  const bsPtr = M._malloc(48);
  // Glue Emscripten tự thay M._updateBlendShape sau lần gọi đầu, nên đếm qua một Module riêng.
  let calls = 0;
  const counted = { _updateBlendShape: (...args) => { calls++; return M._updateBlendShape(...args); } };
  const scope = { VIDEO_FPS: 25, bsPtr, Module: counted };
  const source = fs.readFileSync(DH + "js/MiniLive2.js", "utf8");
  vm.runInNewContext(source.slice(source.indexOf("let speechClock")), scope);
  const pointer = M._malloc(wav.bytes.length);
  M.HEAPU8.set(wav.bytes, pointer);
  M._setAudioBuffer(pointer, wav.bytes.length);
  M._free(pointer);
  let now = 0;
  if (policy === "after") scope.speechStarted(() => now);
  const duration = wav.samples.length / 16000, frames = [];
  for (let i = 0; (now = i / fps) < duration; i++) {
    if (policy === "after") scope.updateMouth(); else counted._updateBlendShape(bsPtr, 48);
    const bs = Array.from(new Float32Array(M.HEAPU8.buffer, bsPtr, 6));
    // Khung âm đang hiện trên miệng là khung thứ calls - 1, tâm của nó ở (calls - 0.5) × 40 ms.
    frames.push({ t: now, bs, lagMs: (now - (calls - 0.5) * FRAME) * 1000 });
  }
  return { frames, shownSpeech: Math.min(1, calls * FRAME / duration) };
}

(async () => {
  if (process.argv[2] === "--run") {
    const [file, fps, policy] = process.argv.slice(3);
    process.stdout.write(JSON.stringify(await runInProcess(readWav(file), Number(fps), policy)));
    return;
  }
  const [dir, out] = process.argv.slice(2);
  if (!dir) throw new Error("Thiếu thư mục WAV");
  const clips = fs.readdirSync(dir).filter(f => f.endsWith(".wav")).sort()
    .map(name => ({ name, file: path.join(dir, name), ...readWav(path.join(dir, name)) }));
  // Chọn hệ số blendshape bám độ to tiếng nói nhất ở điều kiện chuẩn 25 FPS làm đại diện độ mở miệng.
  const ideal = clips.map(clip => run(clip, 25, "after"));
  const env = ideal.flatMap((r, c) => r.frames.map(f => envelope(clips[c].samples, f.t)));
  const byChannel = [0, 1, 2, 3, 4, 5].map(j => pearson(env, ideal.flatMap(r => r.frames.map(f => f.bs[j]))));
  const mouth = byChannel.reduce((best, r, j) => (Math.abs(r) > Math.abs(byChannel[best]) ? j : best), 0);
  const sign = Math.sign(byChannel[mouth]);
  const rows = [];
  for (const fps of FPS_LEVELS) {
    for (const policy of ["before", "after"]) {
      const runs = [];
      for (const clip of clips) runs.push({ clip, ...run(clip, fps, policy) });
      const frames = runs.flatMap(r => r.frames.map(f => ({ ...f, env: envelope(r.clip.samples, f.t) })));
      const lags = frames.map(f => f.lagMs);
      const lastLags = runs.map(r => r.frames.at(-1).lagMs);
      rows.push({
        fps, policy,
        lip_sync_r: +pearson(frames.map(f => f.env), frames.map(f => sign * f.bs[mouth])).toFixed(3),
        lag_mean_ms: Math.round(lags.reduce((a, b) => a + b, 0) / lags.length),
        lag_p95_ms: Math.round(percentile(lags, 0.95)),
        lag_end_max_ms: Math.round(Math.max(...lastLags)),
        speech_shown_pct: Math.round(100 * runs.reduce((a, r) => a + r.shownSpeech, 0) / runs.length),
      });
      console.log(JSON.stringify(rows.at(-1)));
    }
  }
  const report = {
    generated_at: new Date().toISOString(), wasm: "DHLiveMini.wasm (vendored, commit 4467e97)", avatar: "assets (male)",
    clips: clips.map(c => ({ name: c.name, seconds: +(c.samples.length / 16000).toFixed(2) })),
    mouth_channel: { index: mouth, r_by_channel_at_25fps: byChannel.map(r => +r.toFixed(3)) },
    method: "Renderer vẽ đều ở mỗi mức FPS; audio thời gian thực, dừng khi hết câu. lip_sync_r: tương quan Pearson "
      + "giữa hệ số miệng hiện trên khung và RMS 40 ms của tiếng tại cùng thời điểm. lag: thời điểm hiện khung trừ "
      + "tâm khung âm đang hiện trên miệng (dương = miệng chậm hơn tiếng).",
    rows,
  };
  if (out) fs.writeFileSync(out, JSON.stringify(report, null, 2) + "\n");
})().catch(error => { console.error(error); process.exit(1); });
