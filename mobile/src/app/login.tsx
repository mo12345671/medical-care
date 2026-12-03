import { useState } from "react";
import { KeyboardAvoidingView, Text, TextInput, View } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../api";
import { useApp } from "../store/app";
import { Banner, Button, Card, Chip, s } from "../ui/components";

export default function Login() {
  const { t, i18n } = useTranslation();
  const setToken = useApp((st) => st.setToken);
  const setServer = useApp((st) => st.setServer);
  const demo = useApp((st) => st.demo);
  const savedUrl = useApp((st) => st.serverUrl);
  const [url, setUrl] = useState(savedUrl);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true); setError(null);
    try {
      if (!demo && !url.trim()) throw new Error(t("login.needServer"));
      await setServer(url, demo);
      const api = getApi();
      const token = mode === "login" ? await api.login(email.trim(), password) : await api.register(email.trim(), password, i18n.language);
      await setToken(token);
    } catch (e) {
      setError(`${t("login.error")}: ${(e as Error).message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <KeyboardAvoidingView style={[s.screen, { justifyContent: "center" }]} behavior="padding">
      <View style={s.content}>
        <Text style={[s.h1, { textAlign: "center" }]}>{t("appName")}</Text>
        <Card testID="connection">
          <Text style={s.muted}>{t("login.connection")}</Text>
          <View style={[s.row, { gap: 8 }]}>
            <Chip label={t("login.demo")} active={demo} onPress={() => void setServer(url, true)} />
            <Chip label={t("login.real")} active={!demo} onPress={() => void setServer(url, false)} />
          </View>
          {!demo && <>
            <Text style={s.muted}>{t("login.server")}</Text>
            <TextInput style={s.input} value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false}
                       keyboardType="url" placeholder="https://example.trycloudflare.com" testID="server" />
            <Text style={s.muted}>{t("login.serverHint")}</Text>
          </>}
        </Card>
        <Card>
          <Text style={s.muted}>{t("login.email")}</Text>
          <TextInput style={s.input} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" testID="email" />
          <Text style={s.muted}>{t("login.password")}</Text>
          <TextInput style={s.input} value={password} onChangeText={setPassword} secureTextEntry testID="password" />
          {error && <Banner kind="sensor" text={error} />}
          <Button title={mode === "login" ? t("login.submit") : t("login.register")} onPress={submit} disabled={busy} testID="submit" />
          <Button kind="secondary" title={mode === "login" ? t("login.switchToRegister") : t("login.switchToLogin")}
                  onPress={() => setMode(mode === "login" ? "register" : "login")} />
        </Card>
        {demo && <Banner kind="info" text={t("login.mock")} />}
      </View>
    </KeyboardAvoidingView>
  );
}
