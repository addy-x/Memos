/** 폰 화면(Index.html)의 코드로, 표준 입력으로 받은 암호 메모의 본문을 열어 봅니다.
 *  node phone_unlock_check.js mobile/Index.html < {"payload": {...}, "password": "..."}  → {"plain": "...", "resealed": {...}}
 *  resealed 는 폰에서 "폰에서 고침"으로 고쳐 저장했을 때의 본문입니다. */
const fs = require("fs");
const vm = require("vm");
const html = fs.readFileSync(process.argv[2], "utf8");
const from = html.indexOf("const b64d ="), to = html.indexOf("// ── 동기화 (바뀐 파일만");
if (from < 0 || to < from) throw new Error("암호 코드를 찾지 못함");
const rounds = html.match(/const LOCK_ITERATIONS = [^;]+;/)[0];
const page = vm.createContext({crypto: require("crypto").webcrypto, TextEncoder, TextDecoder, Uint8Array, atob, btoa, Object, String, Number});
vm.runInContext(rounds + html.slice(from, to), page);
const {payload, password} = JSON.parse(fs.readFileSync(0, "utf8"));
(async () => {
  const opened = await vm.runInContext("unlockPayload", page)(payload, password);
  const resealed = await vm.runInContext("sealBody", page)(opened.ctx, "폰에서 고침");
  console.log(JSON.stringify({plain: opened.plain, resealed}));
})().catch((e) => { console.error(e); process.exit(1); });
