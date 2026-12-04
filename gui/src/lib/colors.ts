export const PID_COLORS = ["#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00", "#f0e442", "#882255"];

const LIGHT_TEXT = new Set(["#0072b2", "#882255"]);

export function pidColor(pid: number) {
  return PID_COLORS[(((pid - 1) % PID_COLORS.length) + PID_COLORS.length) % PID_COLORS.length];
}

export function pidTextColor(pid: number) {
  return LIGHT_TEXT.has(pidColor(pid)) ? "#ffffff" : "#0a0a0a";
}
