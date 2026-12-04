"use client";

import Contiguous from "./memory/Contiguous";
import Replacement from "./memory/Replacement";
import Translate from "./memory/Translate";

export default function Memory({ active }: { active: boolean }) {
  return (
    <div className="flex flex-col gap-4">
      <div className="grid items-start gap-4 2xl:grid-cols-2">
        <Contiguous active={active} />
        <Translate />
      </div>
      <Replacement />
    </div>
  );
}
