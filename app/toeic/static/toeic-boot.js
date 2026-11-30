/* toeic-boot — 装配: 拉会话与总览 → 渲染学习视图; tab 切换懒加载。
   (页面脚本链的最后一环, 家族口径: 顶栏用户菜单不进本页, 账号在「我的」。) */
/* global $, api, state, setView, renderStudy, bindStudy, loadTopics, renderTopics,
         bindTopics, renderMe, bindMe, loadChangelog */
"use strict";

// 开机: 概览 + 本回合队列并行拉; 话题列表也顺手拉 (卡面要显示话题名)
async function boot() {
  bindStudy();
  bindTopics();
  bindMe();
  for (const tab of document.querySelectorAll(".tab")) {
    tab.addEventListener("click", () => switchTab(tab.dataset.view));
  }
  try {
    const [summary, session, topics] = await Promise.all([
      api("/toeic/api/summary"),
      api("/toeic/api/session"),
      api("/toeic/api/topics"),
    ]);
    state.summary = summary;
    state.session = session;
    state.topics = topics;
    state.deck = session.queue.slice();
    state.idx = 0;
    $("#t-streak").hidden = !summary.streak;
    $("#t-streak-n").textContent = summary.streak;
    renderStudy();
  } catch (err) {
    $("#t-progress").textContent = "加载失败, 刷新页面重试";
  }
}

// tab 切换: study 会话已在前端; topics/me 数据懒加载 (首次进才拉)
function switchTab(name) {
  if (name === "study") {
    setView("study");
    renderStudy();
  } else if (name === "topics") {
    setView("topics");
    if (!state.topics) { loadTopics().catch(() => {}); }
    else { renderTopics(); }
  } else if (name === "me") {
    setView("me");
    renderMe().catch(() => {});
    loadChangelogOnce();
  }
}

// 更新日志懒加载一次 (me 视图首次进入)
let changelogPulled = false;
function loadChangelogOnce() {
  if (changelogPulled) { return; }
  changelogPulled = true;
  loadChangelog().catch(() => {});
}

boot();
