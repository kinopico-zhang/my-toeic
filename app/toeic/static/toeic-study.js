/* toeic-study — 学习视图: 翻卡 + 判分 + 音频 + 进度行 (DOM 层)。
   卡组逻辑 (重排/高亮) 在 toeic-cards.js。 */
/* global $, api, state, highlightExample, requeueCard, dropCard, toast */
/* exported renderStudy, bindStudy */
"use strict";

// 渲染当前卡 (deck[idx]): 正面词/音标/话题, 背面释义/例句; 翻面态复位
function renderStudy() {
  const deck = state.deck;
  const total = state.session ? state.session.queue.length : 0;
  const card = deck[state.idx];
  $("#flip").classList.remove("on");
  state.flipped = false;
  $("#grade-row").hidden = true;
  $("#c-audio").hidden = false;
  if (!card) {
    $("#flip-wrap").hidden = true;
    $("#done").hidden = false;
    $("#done-sub").textContent = doneSub();
    $("#t-progress").textContent = "今日完成";
    return;
  }
  $("#flip-wrap").hidden = false;
  $("#done").hidden = true;
  $("#t-progress").textContent = `第 ${state.idx + 1} / ${deck.length} 张`
    + (total !== deck.length ? ` (今日 ${total} 张)` : "");
  const topicZh = topicNameOf(card);
  $("#c-topic").textContent = topicZh ? `话题 · ${topicZh}` : "";
  $("#c-topic").hidden = !topicZh;
  $("#c-word").textContent = card.word;
  $("#c-phon").textContent = card.phonetic || "";
  $("#c-word-sm").textContent = card.word + (card.phonetic ? `  ${card.phonetic}` : "");
  const zhBox = $("#c-zh");
  zhBox.replaceChildren();
  for (const line of String(card.zh).split("\n")) {
    const span = document.createElement("span");
    span.textContent = line;
    zhBox.appendChild(span);
  }
  $("#c-example").innerHTML =
    card.example ? highlightExample(card.example, card.word) : "";
  $("#c-example").hidden = !card.example;
  $("#c-example-zh").textContent = card.example_zh || "";
  $("#c-example-zh").hidden = !card.example_zh;
}

// 话题中文名 (卡正面右上角小标): 取词所属第一个话题
function topicNameOf(card) {
  const topics = state.topics;
  if (!topics || !card.topics || !card.topics.length) { return ""; }
  const hit = topics.find((t) => t.id === card.topics[0]);
  return hit ? hit.zh : "";
}

// 完成态副文案: 掌握量 + 明日新词 (到期的卡背完才算完成态, 不必再报)
function doneSub() {
  const s = state.summary;
  if (!s) { return ""; }
  return `已掌握 ${s.mastered} / ${s.total} 词 · 明天再发新词 ${s.new_per_day} 张`;
}

// 翻面 (点卡片或键盘空格)
function flipCurrent() {
  if (!state.deck.length) { return; }
  state.flipped = !state.flipped;
  $("#flip").classList.toggle("on", state.flipped);
  $("#grade-row").hidden = !state.flipped;
  $("#c-audio").hidden = state.flipped;   // 音频钮浮在正面位, 翻面收起
}

// 判分: known → 出队; 不 known → 往后挪 2 张稍后再见; 判完拉下一张
async function grade(known) {
  const card = state.deck[state.idx];
  if (!card || !state.flipped) { return; }
  try {
    const resp = await api("/toeic/api/grade",
                           { method: "POST", body: { word: card.id, known } });
    if (state.summary) {
      state.summary.new_remaining = resp.new_remaining;
      state.summary.streak = resp.streak;
    }
    state.totalDone += 1;
    // 认识 → 出队; 不认识 → 挪到 2 张之后 (当前位自然露下一张)
    state.deck = known ? dropCard(state.deck, state.idx)
      : requeueCard(state.deck, state.idx);
    if (state.idx >= state.deck.length) { state.idx = 0; }
    renderStudy();
    $("#t-streak").hidden = !resp.streak;
    $("#t-streak-n").textContent = resp.streak;
  } catch (err) {
    toast(err.message);
  }
}

// 绑定: 点卡翻面 / 判分钮 / 音频钮 / 完成态跳词库
function bindStudy() {
  $("#flip").addEventListener("click", flipCurrent);
  $("#grade-yes").addEventListener("click", () => grade(true));
  $("#grade-no").addEventListener("click", () => grade(false));
  $("#c-audio").addEventListener("click", () => {
    const card = state.deck[state.idx];
    if (!card) { return; }
    playAudio(card);
  });
  $("#done-go").addEventListener("click", () => {
    document.querySelector('[data-view="topics"]').click();
  });
}

// 播发音: 第一层词条放随仓 mp3 (每次新起不叠音, iOS 首次须在手势内起播);
// 第二三层无音频源, 落到设备 TTS 朗读 (无 speechSynthesis 就静默)
function playAudio(card) {
  if (card.audio) {
    try {
      const audio = new Audio(`/toeic/static/audio/${card.audio}`);
      audio.play().catch(() => { /* 自动播放策略拦了就算了 */ });
    } catch (err) { /* 音频起不来不影响背卡 */ }
    return;
  }
  if (!("speechSynthesis" in window)) { return; }
  const utter = new SpeechSynthesisUtterance(card.word);
  utter.lang = "en-US";
  utter.rate = 0.9;
  speechSynthesis.cancel();
  speechSynthesis.speak(utter);
}
