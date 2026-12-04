/* DealMind adapter for local avatar video and speech. */
const params = new URLSearchParams(location.search);
const channel = params.get('channel');
const send = (type, id) => parent.postMessage({ channel, type, id }, location.origin);
let context, source, utterance, revision = 0, ready = false;
const enableAudio = document.getElementById('enableAudio');

// Context time now leaving the speakers; getOutputTimestamp includes the device output latency.
function audibleTime() {
    const stamp = context.getOutputTimestamp?.();
    if (stamp?.performanceTime > 0) return stamp.contextTime + (performance.now() - stamp.performanceTime) / 1000;
    return context.currentTime - (context.outputLatency || 0);
}

function interrupt() {
    revision++;
    speechStopped();
    if (source) { source.onended = null; source.stop(); source.disconnect(); source = null; }
    if (ready) Module._clearAudio();
    enableAudio.hidden = true;
    if (utterance !== undefined) { send('ended', utterance); utterance = undefined; }
}

function fail() {
    send('error');
    interrupt();
    isPaused = true;
    videoProcessor.pause();
}

enableAudio.addEventListener('click', () => void context?.resume());
window.addEventListener('error', fail);
window.addEventListener('unhandledrejection', fail);
window.addEventListener('pagehide', () => { interrupt(); void context?.close(); });
window.addEventListener('message', async (event) => {
    if (event.origin !== location.origin || event.source !== parent || event.data?.channel !== channel) return;
    const { type, id, wav } = event.data;
    if (type === 'interrupt') { interrupt(); return; }
    if (type === 'expression') {
        if (ready && params.get('gender') !== 'female' && Object.hasOwn(CONFIG.expressionFrames, event.data.expression)) {
            videoProcessor.setExpression(event.data.expression);
        }
        return;
    }
    if (type !== 'speak' || !ready || !Number.isSafeInteger(id) || !(wav instanceof ArrayBuffer)
        || wav.byteLength < 44 || wav.byteLength > 8_000_000) return;
    interrupt();
    const current = revision;
    utterance = id;
    try {
        context ??= new AudioContext();
        enableAudio.hidden = context.state !== 'suspended';
        await context.resume();
        if (current !== revision) return;
        enableAudio.hidden = true;
        const audio = await context.decodeAudioData(wav.slice(0));
        if (current !== revision) return;
        const pointer = Module._malloc(wav.byteLength);
        try {
            Module.HEAPU8.set(new Uint8Array(wav), pointer);
            Module._setAudioBuffer(pointer, wav.byteLength);
        } finally { Module._free(pointer); }
        source = context.createBufferSource();
        source.buffer = audio;
        source.connect(context.destination);
        source.onended = () => interrupt();
        const startAt = context.currentTime;
        source.start(startAt);
        speechStarted(() => audibleTime() - startAt);
        send('started', id);
    } catch (error) { if (current === revision) { console.error('DH_live audio failed:', error); fail(); } }
});

(async () => {
    try {
        if (!isSecureContext || !gl) throw new Error('HTTPS/localhost and WebGL2 required');
        const assets = params.get('gender') === 'female' ? 'assets2' : 'assets';
        // Both supplied customer clips keep their original backgrounds.
        CONFIG.chromaKeyEnabled = false;
        // Keep the video and landmarks on the same revision in browser caches.
        const version = assets === 'assets' ? '?v=expressions-4' : '?v=female-4ad66e78-1';
        CONFIG.videoSrc = `${assets}/01.mp4${version}`;
        CONFIG.dataSrc = `${assets}/combined_data.json.gz${version}`;
        await createQtAppInstance({ locateFile: (file) => file, onAbort: fail });
        await newVideoTask();
        if (assets === 'assets') videoProcessor.setExpression(Object.hasOwn(CONFIG.expressionFrames, params.get('expression')) ? params.get('expression') : 'neutral');
        ready = true;
        send('ready');
    } catch (error) { console.error('DH_live initialization failed:', error); fail(); }
})();
