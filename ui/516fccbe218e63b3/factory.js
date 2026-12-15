const VERSION_OFFSET = 0x2000;
const VERSION_LENGTH = 16;
export const FACTORY_VERSION = '8.01.49';
export const FACTORY_PACKAGE_SIZE = 120830;
const FACTORY_SHA256 = 'e9f1779cb1017aeba22dd5d5299c351399bb0ee409ed72e45b7bc203e30f50fd';
// Quansheng update container: repeating XOR mask and CRC16/XMODEM trailer.
const mask = Uint8Array.from((
  '4722c0525d574894b16060db6fe34c7cd84ad68b30ec25e04cd9007fbfe35405' +
  'e93a976bb06e0cfbb11ae2c9c15647e9baf142b6675f0f96f7c93c841b26e14e' +
  '3b6f66e6a06ab0bfc6a5703aba189e271a535b71b1941e18f2d6810222fd5a28' +
  '91dbba5d64c6fe86839c501c730311d6af30f42c77b27dbb3f29285722d6928b'
).match(/../g), pair => parseInt(pair, 16));

export async function unpackFactoryFirmware(container) {
  if (container.length !== FACTORY_PACKAGE_SIZE) {
    throw Error('请选择泉盛 UV-K10 Pro 中文原厂 8.01.49 的升级 BIN。');
  }
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', container)),
    byte => byte.toString(16).padStart(2, '0')).join('');
  if (digest !== FACTORY_SHA256) {
    throw Error('文件的 SHA-256 与已核对的泉盛原厂升级包不一致。');
  }

  const body = container.subarray(0, -2);
  const decoded = body.map((byte, i) => byte ^ mask[i % mask.length]);
  const version = decoded.slice(VERSION_OFFSET, VERSION_OFFSET + VERSION_LENGTH);
  if (new TextDecoder().decode(version).replace(/\0+$/, '') !== FACTORY_VERSION) {
    throw Error('原厂升级包版本字段异常。');
  }
  const image = new Uint8Array(decoded.length - VERSION_LENGTH);
  image.set(decoded.subarray(0, VERSION_OFFSET));
  image.set(decoded.subarray(VERSION_OFFSET + VERSION_LENGTH), VERSION_OFFSET);
  return {image, version};
}
