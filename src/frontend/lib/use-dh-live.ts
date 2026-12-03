"use client";

import { useEffect, useState } from "react";
import { CustomerAvatar, type AvatarState } from "./dh-live";

export function useDHLive() {
  const [status, setStatus] = useState<{ state: AvatarState; error: string }>({ state: "off", error: "" });
  const [avatar] = useState(() => new CustomerAvatar((state, error) => setStatus({ state, error })));
  useEffect(() => {
    const stop = () => avatar.stop();
    window.addEventListener("pagehide", stop);
    return () => { window.removeEventListener("pagehide", stop); avatar.stop(); };
  }, [avatar]);
  return { avatar, ...status };
}
