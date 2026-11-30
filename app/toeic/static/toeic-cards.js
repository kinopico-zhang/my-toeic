/* toeic-cards — 纯逻辑 (无 DOM 依赖, UMD 尾巴供 node --test)。
   例句高亮 / 卡组重排 / 盒子标签 / 进度文案, 页面脚本与单测共用。 */
/* exported highlightExample, requeueCard, dropCard, boxTag, studyStats */

// 词形兜底: 例句里未必是原形 (occupy → occupied)。先按原形找, 找不到再按
// 词干前缀 (去掉词尾 e/y/ed/s) 在词边界上匹配; 都没有就原文返回 (只转义)。
function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[ch]);
}

function highlightExample(example, word) {
  const src = escapeHtml(example);
  const target = String(word).toLowerCase();
  if (!target) { return src; }
  let re = new RegExp(`\\b${escapeRegExp(target)}\\b`, "i");
  if (!re.test(src)) {
    const stem = stemOf(target);
    if (stem.length >= 3) {
      re = new RegExp(`\\b${escapeRegExp(stem)}[a-z]*`, "i");
    }
  }
  return src.replace(re, (m) => `<b class="hl">${m}</b>`);
}

function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function stemOf(word) {
  return word.replace(/(?:e|y|ed|es|s)$/, "");
}

// 卡组重排: 判「不认识」的卡不删除, 往后挪 gap 张 (夹在未见的卡中间,
// 同一回合稍后再见; 队尾兜底)。返回新数组, 原数组不动。
function requeueCard(cards, index, gap = 2) {
  if (index < 0 || index >= cards.length) { return cards.slice(); }
  const out = cards.slice();
  const [card] = out.splice(index, 1);
  out.splice(Math.min(index + gap, out.length), 0, card);
  return out;
}

// 判「认识」的卡直接出队。返回新数组。
function dropCard(cards, index) {
  if (index < 0 || index >= cards.length) { return cards.slice(); }
  const out = cards.slice();
  out.splice(index, 1);
  return out;
}

// 盒子标签: 0 生词 / 6 已掌握 / 其余「盒 n」(复习间隔 1/2/4/7/15/30 天)
function boxTag(box) {
  if (box <= 0) { return "生词"; }
  if (box >= 6) { return "已掌握"; }
  return `盒 ${box}`;
}

// 会话统计: 本回合还剩几张 + 新词几张 (box 0 且 reps 0 = 没判过的新词)
function studyStats(deck) {
  const fresh = deck.filter((c) => c.reps === 0 && c.box === 0).length;
  return { left: deck.length, fresh };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { escapeHtml, highlightExample, requeueCard, dropCard,
                     boxTag, studyStats };
}
