'use strict';

const $ = id => document.getElementById(id);
const manualBox = $('manualBox');

$('proxyMode').addEventListener('change', () => {
  manualBox.hidden = $('proxyMode').value !== 'manual';
});

window.desktopSetup.load().then(cfg => {
  $('token').value = cfg.agentEngineToken || '';
  $('proxyMode').value = cfg.proxyMode || 'off';
  $('httpProxy').value = cfg.httpProxy || '';
  $('httpsProxy').value = cfg.httpsProxy || '';
  manualBox.hidden = $('proxyMode').value !== 'manual';
});

function setBusy(busy, text) {
  $('save').disabled = busy;
  $('skip').disabled = busy;
  $('status').textContent = text || '';
}

$('save').addEventListener('click', async () => {
  setBusy(true, '正在写入配置并启动内嵌后端…');
  const result = await window.desktopSetup.save({
    agentEngineToken: $('token').value.trim(),
    proxyMode: $('proxyMode').value,
    httpProxy: $('httpProxy').value.trim(),
    httpsProxy: $('httpsProxy').value.trim(),
  });
  if (!result || result.ok !== true) setBusy(false, '启动失败，请查看后端日志。');
});

$('skip').addEventListener('click', async () => {
  setBusy(true, '正在以离线模式启动…');
  await window.desktopSetup.skip();
});
