'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('desktopSetup', {
  load: () => ipcRenderer.invoke('desktop:load-config'),
  save: cfg => ipcRenderer.invoke('desktop:save-config', cfg),
  skip: () => ipcRenderer.invoke('desktop:skip-setup'),
});
