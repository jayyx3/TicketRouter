import { useEffect, useState } from "react";
import { getJson } from "./api";
import type { Options } from "./types";

let request: Promise<Options> | null = null;

/** Categories, urgencies and teams, loaded once from the server. */
export function useOptions(): Options | null {
  const [options, setOptions] = useState<Options | null>(null);
  useEffect(() => {
    request ??= getJson<Options>("/api/options");
    request.then(setOptions).catch(() => {
      request = null;
    });
  }, []);
  return options;
}
