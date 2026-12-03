import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";

import { getApi } from "../api";
import { useApp } from "../store/app";

export function useBabies() {
  const token = useApp((st) => st.token);
  return useQuery({ queryKey: ["babies"], queryFn: () => getApi().babies(), enabled: !!token });
}

/** Selected baby (first one by default). */
export function useBaby() {
  const babies = useBabies();
  const babyId = useApp((st) => st.babyId);
  const setBabyId = useApp((st) => st.setBabyId);
  const list = babies.data ?? [];
  const baby = list.find((b) => b.id === babyId) ?? list[0] ?? null;
  useEffect(() => { if (baby && baby.id !== babyId) void setBabyId(baby.id); }, [baby, babyId, setBabyId]);
  return { baby, babies: list, query: babies, setBabyId };
}
