import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ScrollView, Text, TextInput } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../api";
import { useBaby } from "../lib/useBaby";
import { Banner, Button, Card, s } from "../ui/components";

export default function Profile() {
  const { t } = useTranslation();
  const { baby, setBabyId } = useBaby();
  const qc = useQueryClient();
  const [creating, setCreating] = useState(!baby);
  const [name, setName] = useState("");
  const [birth, setBirth] = useState(new Date().toISOString().slice(0, 10));
  const [ga, setGa] = useState("39");
  const [weight, setWeight] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (baby && !creating) {
      setName(baby.name); setBirth(baby.birth_date); setGa(String(baby.gestational_age_weeks));
      setWeight(baby.birth_weight_g ? String(baby.birth_weight_g) : "");
    }
  }, [baby, creating]);

  const save = useMutation({
    mutationFn: async () => {
      const body = { name: name.trim(), birth_date: birth.trim(), gestational_age_weeks: Number(ga),
                     birth_weight_g: weight ? Number(weight) : null };
      if (!/^\d{4}-\d{2}-\d{2}$/.test(body.birth_date)) throw new Error(t("profile.birthDate"));
      if (!body.name || !(body.gestational_age_weeks >= 22 && body.gestational_age_weeks <= 44)) throw new Error(t("profile.ga"));
      return creating || !baby ? getApi().createBaby(body) : getApi().updateBaby(baby.id, body);
    },
    onSuccess: async (b) => {
      await qc.invalidateQueries({ queryKey: ["babies"] });
      await setBabyId(b.id); setCreating(false); setMsg(t("profile.saved"));
    },
    onError: (e) => setMsg((e as Error).message),
  });

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content} testID="profile">
      {baby && !creating && (
        <Card>
          <Text style={s.h1}>{baby.name}</Text>
          <Text style={s.text}>{t("profile.age")}: {baby.age_days} {t("profile.days")} · {baby.preterm ? t("profile.preterm") : t("profile.term")}</Text>
          <Text style={s.muted}>{t("profile.group")}: {baby.rule_group}</Text>
        </Card>
      )}
      <Card>
        <Text style={s.muted}>{t("profile.name")}</Text>
        <TextInput style={s.input} value={name} onChangeText={setName} testID="baby-name" />
        <Text style={s.muted}>{t("profile.birthDate")}</Text>
        <TextInput style={s.input} value={birth} onChangeText={setBirth} />
        <Text style={s.muted}>{t("profile.ga")}</Text>
        <TextInput style={s.input} value={ga} onChangeText={setGa} keyboardType="numeric" />
        <Text style={s.muted}>{t("profile.weight")}</Text>
        <TextInput style={s.input} value={weight} onChangeText={setWeight} keyboardType="numeric" />
        {msg && <Banner kind="info" text={msg} />}
        <Button title={creating || !baby ? t("profile.add") : t("profile.save")} onPress={() => save.mutate()} disabled={save.isPending} testID="save-baby" />
      </Card>
      {baby && !creating && <Button kind="secondary" title={t("profile.add")} onPress={() => { setCreating(true); setName(""); setWeight(""); }} />}
    </ScrollView>
  );
}
