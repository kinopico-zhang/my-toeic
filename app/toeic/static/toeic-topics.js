/* toeic-topics — 词库视图: 50 话题列表 + 话题内词表 (DOM 层)。 */
/* global $, esc, api, state, boxTag, setView */
/* exported loadTopics, renderTopics, bindTopics */
"use strict";

// 拉话题进度 (一次, 存 state; 判分会话后回来重拉刷新进度条)
async function loadTopics() {
  state.topics = await api("/toeic/api/topics");
  renderTopics();
}

// 话题列表: 中文名 + 英文小字 + 学习进度条 + 计数
function renderTopics() {
  const box = $("#topic-list");
  box.replaceChildren();
  for (const t of state.topics) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "topic-row";
    row.innerHTML =
      `<span class="tr-name">${esc(t.zh)}<i>${esc(t.en)}</i></span>` +
      `<span class="tr-count">${t.studied}/${t.total}</span>` +
      `<span class="tr-bar"><b style="width:${barPct(t)}"></b></span>`;
    row.addEventListener("click", () => openTopic(t.id));
    box.appendChild(row);
  }
}

function barPct(t) {
  return t.total ? Math.round((t.studied / t.total) * 100) : 0;
}

// 话题详情: 拉词表渲染, 视图切 topic-detail (tab 全灭, 返回键回列表)
async function openTopic(topicId) {
  state.topicId = topicId;
  state.words = await api(`/toeic/api/words?topic=${encodeURIComponent(topicId)}`);
  const t = state.topics.find((x) => x.id === topicId);
  $("#td-name").textContent = t ? `${t.zh} · ${t.en}` : topicId;
  const box = $("#word-list");
  box.replaceChildren();
  for (const w of state.words) {
    const row = document.createElement("div");
    row.className = "word-row";
    row.innerHTML =
      `<span class="wr-word">${esc(w.word)}<i>${esc(w.phonetic || "")}</i></span>` +
      `<span class="wr-zh">${esc(firstLine(w.zh))}</span>` +
      `<span class="wr-box ${w.box >= 6 ? "mastered" : w.box >= 1 ? "learned" : ""}">` +
      `${esc(boxTag(w.box))}</span>`;
    row.addEventListener("click", () => playRowAudio(w.audio));
    box.appendChild(row);
  }
  setView("topic-detail");
}

// 释义首行 (列表里一行放不下多行释义)
function firstLine(zh) {
  return String(zh).split("\n")[0];
}

// 行点按播发音 (词表浏览顺手听)
function playRowAudio(file) {
  try {
    const audio = new Audio(`/toeic/static/audio/${file}`);
    audio.play().catch(() => { /* 播不了就算 */ });
  } catch (err) { /* 音频起不来不影响浏览 */ }
}

function bindTopics() {
  $("#td-back").addEventListener("click", () => {
    setView("topics");
    loadTopics();   // 顺便刷新进度条 (会话里判过的词)
  });
}
