const messages = document.querySelector("#messages");
const timeline = document.querySelector("#timeline");
const form = document.querySelector("#run-form");
const workspaceForm = document.querySelector("#workspace-form");
const workspaceName = document.querySelector("#workspace-name");
const workspaceRequirement = document.querySelector("#workspace-requirement");
const workspaceButton = document.querySelector("#workspace-button");
const activeWorkspaceLabel = document.querySelector("#active-workspace");
const taskInput = document.querySelector("#task");
const runButton = document.querySelector("#run-button");
const clearButton = document.querySelector("#clear-button");
const runIdLabel = document.querySelector("#run-id");

let eventSource = null;
let activeWorkspace = "";

function appendMessage(role, text) {
  const node = document.createElement("article");
  node.className = `message ${role}`;
  node.innerHTML = `<div class="label">${role}</div><div>${escapeHtml(text)}</div>`;
  messages.appendChild(node);
  messages.scrollTop = messages.scrollHeight;
}

function appendEvent(event) {
  const node = document.createElement("article");
  node.className = `event ${event.type}`;
  const detail = event.data && Object.keys(event.data).length
    ? `<pre>${escapeHtml(JSON.stringify(event.data, null, 2))}</pre>`
    : "";
  node.innerHTML = `
    <div class="label">${escapeHtml(event.type)}</div>
    <div class="meta"><span>${escapeHtml(event.timestamp || "")}</span></div>
    <div class="body">${escapeHtml(event.message || "")}</div>
    ${detail}
  `;
  timeline.appendChild(node);
  timeline.scrollTop = timeline.scrollHeight;
  if (event.type === "final") {
    appendMessage("agent", event.message || "");
    runButton.disabled = false;
    closeEvents();
  }
}

function closeEvents() {
  if (eventSource) {
    eventSource.close();
    eventSource = null;
  }
}

async function loadStatus() {
  const response = await fetch("/api/status");
  const status = await response.json();
  document.querySelector("#workspace").textContent = status.workspace;
  document.querySelector("#model").textContent = status.model;
  document.querySelector("#mode").textContent = status.mode;
  document.querySelector("#guards").textContent =
    `tools:${status.native_tool_call ? "native" : "json"} timeout:${status.timeout_seconds}s max:${status.max_tokens}/${status.context_window} write:${status.allow_write ? "on" : "off"} shell:${status.allow_shell ? "on" : "off"}`;
}

workspaceForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const name = workspaceName.value.trim();
  const requirement = workspaceRequirement.value.trim();
  if (!name || !requirement) return;
  workspaceButton.disabled = true;
  const response = await fetch("/api/workspaces", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({name, requirement}),
  });
  const payload = await response.json();
  workspaceButton.disabled = false;
  if (!response.ok) {
    appendMessage("agent", payload.error || "Failed to create workspace");
    return;
  }
  activeWorkspace = payload.workspace;
  activeWorkspaceLabel.textContent = activeWorkspace;
  appendMessage("agent", `已创建任务工作区：${payload.workspace}\n生成文件：\n${payload.files.join("\n")}`);
  taskInput.value = buildStepPrompt("requirements");
});

document.querySelectorAll(".workflow-step").forEach((button) => {
  button.addEventListener("click", () => {
    if (!activeWorkspace) {
      appendMessage("agent", "请先创建任务工作区，再选择工作流步骤。");
      return;
    }
    taskInput.value = buildStepPrompt(button.dataset.step);
    taskInput.focus();
  });
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const task = taskInput.value.trim();
  if (!task) return;
  closeEvents();
  appendMessage("user", task);
  timeline.innerHTML = "";
  runButton.disabled = true;
  const response = await fetch("/api/runs", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({task, workspace: activeWorkspace}),
  });
  const payload = await response.json();
  if (!response.ok) {
    appendMessage("agent", payload.error || "Failed to start run");
    runButton.disabled = false;
    return;
  }
  runIdLabel.textContent = payload.run_id;
  eventSource = new EventSource(payload.events_url);
  eventSource.addEventListener("agent", (message) => {
    appendEvent(JSON.parse(message.data));
  });
  eventSource.onerror = () => {
    runButton.disabled = false;
    closeEvents();
  };
});

clearButton.addEventListener("click", () => {
  messages.innerHTML = "";
  timeline.innerHTML = "";
  runIdLabel.textContent = "idle";
  closeEvents();
  runButton.disabled = false;
});

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

loadStatus().catch(() => {
  document.querySelector("#workspace").textContent = "status unavailable";
});

function buildStepPrompt(step) {
  const workspace = activeWorkspace || workspaceName.value.trim() || "incremental-sync-cli";
  const prompts = {
    requirements:
      `请在 ${workspace} 工作区内执行需求分析：读取 original_requirement.md，补全 00_problem_brief.md、01_mvp_scope.md、02_requirements.md。输出完成摘要，不要修改其他目录。`,
    design:
      `请在 ${workspace} 工作区内执行设计方案：读取 00_problem_brief.md、01_mvp_scope.md、02_requirements.md，补全 03_design.md。设计必须聚焦 MVP，包含 CLI 合约、核心模块、数据结构、错误处理和测试策略。`,
    tasks:
      `请在 ${workspace} 工作区内执行任务拆解：读取 03_design.md，补全 04_tasks.md 和 05_test_plan.md。任务要能按顺序独立验证，最后包含 Review 和交付报告任务。`,
    implement:
      `请在 ${workspace} 工作区内实现当前任务：读取 04_tasks.md，选择第一个未完成的 MVP 任务，只修改 src/、tests/ 和必要文档，完成后说明修改文件、测试命令、测试结果和风险。`,
    report:
      `请在 ${workspace} 工作区内执行收尾：对照 04_tasks.md、05_test_plan.md、06_review_checklist.md 检查实现结果，运行可用测试，并补全 07_final_report.md。`,
  };
  return prompts[step] || prompts.requirements;
}
