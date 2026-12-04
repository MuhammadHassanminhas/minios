export const THEME_KEY = "minios-theme";

export const SIDEBAR_KEY = "minios-sidebar";

export const BOOT_SCRIPT = `try{var d=document.documentElement;d.dataset.theme=localStorage.getItem("${THEME_KEY}")==="dark"?"dark":"light";d.dataset.sidebar=localStorage.getItem("${SIDEBAR_KEY}")==="collapsed"?"collapsed":"expanded"}catch(e){}`;
