/* ================= 联机初始档静态常量表（offline-0.9） =================
   来源：联机正式版起点快照 e61fa69 的 engine.js CFG / 客户端初始档口径。
   ❗只抄【新号初始档静态常量】，不抄基准截图那个第 58 年后期存档值
     （360/360 血、590/590 真元、650/650 经验、空窍 1000 等一律不进表）。
   两边共用同一份字段口径：气血/真元上限与当前值、力量/速度、经验、
   寿元、元海、空窍、天赋日增、转数/境界、技能位、蛊虫袋与图鉴。

   本文件是纯数据模块：不创建连接、不读地址、不请求、不写 DOM。
   由 client.html 在 engine.js 之后、offline-shim.js 之前引入；
   offline-shim.js 的 defaultState() 从这里取值，规则层 engine.js 不动。

   结算 / 升级 / 寿元 / 元海仍按同一套本地公式（同源 ENGINE）：
     dailyExpGain / addExp / dailyRecover / canLevel / leftYears / zhenyuanMaxOf。
   导入存档完整恢复：saveState 写回 state_v1，loadState 优先于本表。 */
(function (w) {
  'use strict';
  var S = {
    /* —— 新号初始档（联机版初始值与字段口径，非后期存档） —— */
    hp: 100, hpMax: 100,
    zhenyuan: 50, zhenyuanMax: 50,
    exp: 0, expNeed: 100,
    power: 12, speed: 10,
    leftYears: 60,
    seaRatio: 0.12, qiaoCap: 1,
    talentRate: 0.012, expBuffDays: 0,
    zhuan: 1, realm: '一转·初窍', aptitude: '乙等',
    stones: 0, merit: 0,
    equipped: ['月光蛊', '溪流蛊', '熊力蛊', '灵涎蛊'],
    bag: [], codexSeen: [],
    dead: false, canLevel: false, wineActive: false,
    gender: '男', village: '青茅山', lp: ['凡人', '蛊师'],
    /* —— 规则层同源常量（只标口径，不复制 engine.js 的数值实现） —— */
    rules: {
      dailyExpGain: 'ENGINE.dailyExpGain(expNeed, talentRate, buffActive)',
      addExp: 'ENGINE.addExp(p, gain)',
      dailyRecover: 'ENGINE.dailyRecover(p, d)',
      canLevel: 'ENGINE.canLevel(p)',
      leftYears: 'ENGINE.leftYears(burnedDays, lifeBonusDays)',
      zhenyuanMaxOf: 'ENGINE.zhenyuanMaxOf(qiaoCap, seaRatio)',
      note: '规则实现只在 engine.js；本表不重复定义，避免双份口径分叉'
    },
    /* —— 明确排除的后期存档值（防误抄，只作校验用） —— */
    forbiddenLateSave: { hpMax: 360, zhenyuanMax: 590, expNeed: 650, qiaoCap: 1000, seaRatio: 0.59 },
    version: 'offline-0.9-initial-stats'
  };
  /* 冻结：表现层只读，任何写入都会静默失败而不是悄悄改基准 */
  try { if (w.Object && Object.freeze) Object.freeze(S.equipped), Object.freeze(S.rules), Object.freeze(S); } catch (e) { }
  w.QM_INITIAL_STATS = S;
  if (typeof module !== 'undefined' && module.exports) module.exports = S;
})(typeof window !== 'undefined' ? window : this);
