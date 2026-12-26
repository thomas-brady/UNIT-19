// Sphero BOLT over Web Bluetooth (Sphero "v2" packet protocol, as in spherov2.py).
const API_SERVICE = '00010001-574f-4f20-5370-6865726f2121';
const API_CHAR = '00010002-574f-4f20-5370-6865726f2121';
const AUTH_SERVICE = '00020001-574f-4f20-5370-6865726f2121';
const AUTH_CHAR = '00020005-574f-4f20-5370-6865726f2121';

const SOP = 0x8d, EOP = 0xd8, ESC = 0xab;
const ESCAPES = { [ESC]: 0x23, [SOP]: 0x05, [EOP]: 0x50 };
const POWER = 0x13, DRIVE = 0x16, IO = 0x1a;
const PRIMARY = 1, SECONDARY = 2;   // the BOLT has two processors

export function buildPacket(did, cid, seq, data = [], processor = null) {
  const body = processor === null
    ? [0x0a, did, cid, seq, ...data]
    : [0x3a, 0x10 | processor, 0x01, did, cid, seq, ...data];
  body.push(0xff - (body.reduce((a, b) => a + b, 0) & 0xff));
  const out = [SOP];
  for (const b of body) {
    if (b in ESCAPES) out.push(ESC, ESCAPES[b]); else out.push(b);
  }
  out.push(EOP);
  return Uint8Array.from(out);
}

const byte = v => Math.max(0, Math.min(255, Math.round(v)));

export class Bolt {
  constructor(onDisconnect = () => {}) {
    this.onDisconnect = onDisconnect;
    this.device = null;
    this.char = null;
    this.seq = 0;
    this.queue = Promise.resolve();
    this.drivePending = null;
  }

  get connected() { return !!(this.char && this.device?.gatt.connected); }
  get name() { return this.device?.name ?? ''; }

  async connect() {
    if (!navigator.bluetooth) throw new Error('This browser has no Web Bluetooth. Use Chrome or Edge (see the help below).');
    this.device = await navigator.bluetooth.requestDevice({
      filters: [{ namePrefix: 'SB-' }],
      optionalServices: [API_SERVICE, AUTH_SERVICE],
    });
    this.device.addEventListener('gattserverdisconnected', () => { this.char = null; this.onDisconnect(); }, { once: true });
    const server = await this.device.gatt.connect();
    const auth = await (await server.getPrimaryService(AUTH_SERVICE)).getCharacteristic(AUTH_CHAR);
    await auth.writeValueWithResponse(new TextEncoder().encode('usetheforce...band'));
    const char = await (await server.getPrimaryService(API_SERVICE)).getCharacteristic(API_CHAR);
    await char.startNotifications();
    this.char = char;
    await this.send(POWER, 0x0d);                  // wake
    await new Promise(r => setTimeout(r, 1500));
    await this.send(DRIVE, 0x06, [], SECONDARY);   // current direction = heading 0
  }

  send(did, cid, data = [], processor = null) {
    if (!this.connected) return Promise.resolve();
    const packet = buildPacket(did, cid, this.seq, data, processor);
    this.seq = (this.seq + 1) % 0xff;
    this.queue = this.queue.then(async () => {
      if (!this.connected) return;
      for (let i = 0; i < packet.length; i += 20) {
        await this.char.writeValueWithResponse(packet.slice(i, i + 20));
      }
    }).catch(err => console.warn('Sphero write failed', err));
    return this.queue;
  }

  // Only the newest drive command is kept, so a slow link never builds up a backlog.
  drive(speed, heading) {
    const first = this.drivePending === null;
    this.drivePending = [byte(speed), ((Math.round(heading) % 360) + 360) % 360];
    if (!first) return;
    this.queue = this.queue.then(() => {
      const [s, h] = this.drivePending;
      this.drivePending = null;
      this.send(DRIVE, 0x07, [s, h >> 8, h & 0xff, 0], SECONDARY);
    });
  }

  stop(heading = 0) { this.drive(0, heading); }
  resetHeading() { return this.send(DRIVE, 0x06, [], SECONDARY); }

  async setColour([r, g, b]) {
    await this.send(IO, 0x2f, [r, g, b], SECONDARY);            // 8x8 matrix
    await this.send(IO, 0x1c, [0x3f, r, g, b, r, g, b], PRIMARY); // front + back LEDs
  }

  // Blue tail light, used to point the robot "forwards" before resetHeading().
  aimLight() { return this.send(IO, 0x1c, [0x38, 0, 0, 255], PRIMARY); }

  async disconnect() {
    if (!this.connected) return;
    this.stop();
    await this.send(POWER, 0x01);   // sleep
    this.device.gatt.disconnect();
  }
}
