/* toeic-me — 我的视图: 总览卡 + 每日新词量设置 + 更新日志 + 退出 (DOM 层)。 */
/* global $, esc, api, state, toast */
/* exported renderMe, bindMe, loadChangelog */
"use strict";

// 总览卡 + 盒子分布 (每次进视图重拉, 会话后数字是新的)
async function renderMe() {
  state.summary = await api("/toeic/api/summary");
  const s = state.summary;
  state.settings = s.new_per_day;
  const box = $("#me-cards");
  const row = (label, value) =>
    `<div class="m-cell"><b>${value}</b><span>${label}</span></div>`;
  const boxes = s.boxes.map((n, i) => {
    const pct = s.studied ? Math.round((n / s.studied) * 100) : 0;
    return `<div class="b-row"><span class="b-name">${esc(boxName(i))}</span>` +
      `<span class="b-bar"><b style="width:${pct}%"></b></span>` +
      `<span class="b-n">${n}</span></div>`;
  }).join("");
  box.innerHTML =
    `<section class="me-card"><div class="m-grid">` +
    row("总词数", s.total) + row("已学习", s.studied) +
    row("已掌握", s.mastered) + row("连续天数", s.streak) +
    `</div></section>` +
    `<section class="me-card"><h2>记忆盒子</h2>${boxes}` +
    `<p class="me-hint">间隔 1 / 2 / 4 / 7 / 15 / 30 天, 判「不认识」回生词盒。</p></section>`;
  $("#set-value").textContent = s.new_per_day;
}

// 盒子行名: 0 生词 / 1-5 盒 n / 6 已掌握
function boxName(i) {
  if (i === 0) { return "生词"; }
  if (i === 6) { return "已掌握"; }
  return `盒 ${i}`;
}

// 每日新词量: +/- 步进 (1-50), 停 600ms 无操作自动保存
let saveTimer = 0;
function stepSettings(delta) {
  const value = Math.min(50, Math.max(1, state.settings + delta));
  if (value === state.settings) { return; }
  state.settings = value;
  $("#set-value").textContent = value;
  clearTimeout(saveTimer);
  saveTimer = setTimeout(saveSettings, 600);
}

async function saveSettings() {
  try {
    const resp = await api("/toeic/api/settings",
                           { method: "POST", body: { new_per_day: state.settings } });
    state.settings = resp.new_per_day;
    $("#set-value").textContent = resp.new_per_day;
    if (state.summary) { state.summary.new_per_day = resp.new_per_day; }
  } catch (err) {
    toast(err.message);
  }
}

// 更新日志 (懒加载一次)
async function loadChangelog() {
  const box = $("#changelog-body");
  try {
    const entries = await api("/toeic/changelog/api/entries");
    box.replaceChildren();
    for (const v of entries) {
      const sec = document.createElement("details");
      sec.className = "cl-ver";
      const items = v.items.map((it) =>
        `<p><b class="cl-kind">${esc(it.kind)}</b>${esc(it.text)}</p>`).join("");
      sec.innerHTML = `<summary>${esc(v.version)}<i>${esc(v.date)}</i></summary>${items}`;
      box.appendChild(sec);
    }
  } catch (err) {
    box.textContent = `日志加载失败: ${err.message}`;
  }
}

// 退出登录: 清 cookie 回登录页
async function logout() {
  try {
    await api("/toeic/api/logout", { method: "POST" });
  } catch (err) { /* 会话没了也照样回登录页 */ }
  location.replace("/login");
}

function bindMe() {
  $("#set-minus").addEventListener("click", () => stepSettings(-1));
  $("#set-plus").addEventListener("click", () => stepSettings(1));
  $("#me-logout").addEventListener("click", logout);
}
