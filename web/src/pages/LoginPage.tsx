import { LogIn, Plus } from "lucide-react";
import { Link, useSearchParams } from "react-router";

import { api } from "../api";
import { LanguagePicker } from "../components/LanguagePicker";
import { useI18n } from "../i18n";
import { useLoad } from "../useLoad";

export function LoginPage() {
  const { t, errorText } = useI18n();
  const [params] = useSearchParams();
  const { data: meta } = useLoad(api.meta);
  const error = params.get("error");

  return (
    <main className="login">
      <header>
        <Link to="/" className="brand">
          <img src="/abby.png" alt="" />
          AbbyBot
        </Link>
        <LanguagePicker hideLabel />
      </header>
      <div className="login-body">
        <h1>{t("login.title")}</h1>
        <p>{t("login.text")}</p>
        {error && (
          <p className="notice" role="alert">
            {errorText(error)}
          </p>
        )}
        <div className="actions">
          <a className="button primary" href={api.loginUrl}>
            <LogIn size={18} />
            {t("login.button")}
          </a>
          {meta && (
            <a className="button" href={meta.invite_url} target="_blank" rel="noreferrer">
              <Plus size={18} />
              {t("login.invite")}
            </a>
          )}
        </div>
        <p className="hint">{t("login.scopes")}</p>
      </div>
      <img className="login-art" src="/abby-cutout.webp" alt="" />
    </main>
  );
}
