const lang = document.querySelector("#language");
const scenes = document.querySelector(".scenes");
const englishTitle = document.title;
const repo = "https://github.com/tt67wq/blood-code";
const translations = [...document.querySelectorAll("[data-zh]")].map(node => [node, node.textContent]);
const chinese = () => document.documentElement.lang === "zh-CN";

function setLanguage(zh) {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  document.title = zh ? "blood-code — 在终端里写代码" : englishTitle;
  lang.textContent = zh ? "EN" : "中文";
  lang.lang = zh ? "en" : "zh-CN";
  for (const [node, en] of translations) node.textContent = zh ? node.dataset.zh : en;
  for (const link of document.querySelectorAll(".docs")) {
    link.href = zh ? repo + "/blob/main/README.zh-CN.md" : repo + "#readme";
  }
  document.querySelector(".config").href = zh
    ? repo + "/blob/main/README.zh-CN.md#配置"
    : repo + "#configuration";
  for (const button of document.querySelectorAll(".copy")) button.textContent = zh ? "复制" : "Copy";
}

for (const button of scenes.querySelectorAll("button")) {
  button.addEventListener("click", () => {
    for (const item of scenes.querySelectorAll("button")) {
      const selected = item === button;
      item.setAttribute("aria-pressed", String(selected));
      document.getElementById(item.getAttribute("aria-controls")).hidden = !selected;
    }
  });
}
scenes.hidden = false;

for (const block of document.querySelectorAll("li pre")) {
  const code = block.querySelector("code");
  const copy = document.createElement("button");
  copy.className = "copy";
  copy.setAttribute("aria-live", "polite");
  let reset;
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      copy.textContent = chinese() ? "已复制" : "Copied";
    } catch {
      const selection = window.getSelection();
      selection.selectAllChildren(code);
      copy.textContent = chinese() ? "已选中" : "Selected";
    }
    clearTimeout(reset);
    reset = setTimeout(() => { copy.textContent = chinese() ? "复制" : "Copy"; }, 2200);
  });
  block.append(copy);
}

lang.hidden = false;
lang.addEventListener("click", () => setLanguage(!chinese()));
setLanguage(navigator.language.startsWith("zh"));
