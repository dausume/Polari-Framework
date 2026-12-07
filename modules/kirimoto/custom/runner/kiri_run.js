// Slice one STL with Kiri:Moto's own engine, with no person and no screen.
//   electron --no-sandbox kiri_run.js <model.stl> <device.json> <process.json> <out.gcode> [<defaults.json>]
// Starts Kiri:Moto's web server inside this container, opens a hidden page on it, and drives the engine API that
// upstream supports (/lib/kiri/run/engine.js): parse, setDevice, setProcess, slice, prepare, export.
// device.json / process.json are Kiri:Moto's own setting names; what they leave out keeps Kiri:Moto's default.
// With a fifth path, the defaults the engine started from are written there (to see every setting name).
// Exit: 0 a file was written, 1 error, 2 wrong arguments, 3 the server stopped, 4 time limit, 5 the engine gave no G-code.
const { app, BrowserWindow } = require('electron');
const fs = require('fs');
const http = require('http');
const { spawn } = require('child_process');

const args = process.argv.filter(a => !a.startsWith('--')).slice(-5);
const at = args.findIndex(a => a.endsWith('.stl'));
const [stl, deviceFile, processFile, out, defaultsFile] = args.slice(at < 0 ? 0 : at);
const BASE = 'http://127.0.0.1:8080';
const LIMIT_MS = Number(process.env.KIRI_RUN_LIMIT_S || 900) * 1000;
let server = null;
let stopping = false;

function stop(code, words) {
    if (stopping) return;
    stopping = true;
    if (words) console.error('kiri_run: ' + words);
    try { if (server) server.kill('SIGTERM'); } catch (e) { }
    app.exit(code);
}

function serverUp() {
    return new Promise((ok, no) => {
        const until = Date.now() + 120000;
        const again = () => Date.now() > until ? no(new Error('the Kiri:Moto server did not answer in 120 s')) : setTimeout(ask, 500);
        const ask = () => http.get(BASE + '/kiri/manifest.json', r => { r.resume(); r.statusCode === 200 ? ok() : again(); }).on('error', again);
        ask();
    });
}

app.commandLine.appendSwitch('no-sandbox');
app.commandLine.appendSwitch('disable-dev-shm-usage');
app.disableHardwareAcceleration();
setTimeout(() => stop(4, 'no result within the time limit'), LIMIT_MS);

app.whenReady().then(async () => {
    if (!stl || !out) return stop(2, 'usage: kiri_run.js <model.stl> <device.json> <process.json> <out.gcode> [<defaults.json>]');
    const model = fs.readFileSync(stl).toString('base64');
    const device = JSON.parse(fs.readFileSync(deviceFile, 'utf8'));
    const proc = JSON.parse(fs.readFileSync(processFile, 'utf8'));
    server = spawn('gs-app-server', [], { cwd: '/grid', stdio: 'ignore' });
    server.on('exit', code => stop(3, 'the Kiri:Moto server stopped (exit ' + code + ')'));
    await serverUp();
    const win = new BrowserWindow({ show: false, webPreferences: { backgroundThrottling: false } });
    win.webContents.on('console-message', event => {
        if (process.env.KIRI_RUN_VERBOSE) console.error('page: ' + String(event && event.message).slice(0, 300));
    });
    await win.loadURL(BASE + '/kiri/manifest.json');
    const result = await win.webContents.executeJavaScript(`(async () => {
        const { Engine } = await import('/lib/kiri/run/engine.js');
        const bytes = Uint8Array.from(atob(${JSON.stringify(model)}), c => c.charCodeAt(0));
        const engine = new Engine();
        const defaults = JSON.parse(JSON.stringify({ device: engine.settings.device, process: engine.settings.process }));
        await engine.parse(bytes.buffer);
        engine.setDevice(${JSON.stringify(device)}).setProcess(${JSON.stringify(proc)});
        await engine.slice();
        await engine.prepare();
        const gcode = await engine.export();
        return { gcode, defaults, isolated: self.crossOriginIsolated };
    })()`, true);
    if (defaultsFile) fs.writeFileSync(defaultsFile, JSON.stringify(result.defaults, null, 1));
    if (!result.gcode || result.gcode.length < 200) return stop(5, 'the engine returned no G-code');
    fs.writeFileSync(out, result.gcode.replace(/\r\n/g, '\n'));
    console.log('kiri_run: wrote ' + result.gcode.length + ' characters of G-code');
    stop(0);
}).catch(error => stop(1, String(error && error.stack || error).slice(0, 1500)));
