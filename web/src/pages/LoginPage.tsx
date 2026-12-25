import { useSearchParams } from "react-router";

import { api } from "../api";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { useI18n } from "../i18n";
import { useLoad } from "../useLoad";

export function LoginPage() {
  const { t, errorText } = useI18n();
  const [params] = useSearchParams();
  const { data: meta } = useLoad(api.meta);
  const error = params.get("error");

  return (
    <main className="login">
      <div className="login-body">
        <header>
          <span className="brand">AbbyBot</span>
          <LanguageSwitch />
        </header>
        <div className="stack">
          <h1>{t("login.title")}</h1>
          <p>{t("login.text")}</p>
          {error && (
            <p className="notice" role="alert">
              {errorText(error)}
            </p>
          )}
          <div className="actions">
            <a className="button primary" href={api.loginUrl}>
              {t("login.button")}
            </a>
            {meta && (
              <a className="button" href={meta.invite_url} target="_blank" rel="noreferrer">
                {t("login.invite")}
              </a>
            )}
          </div>
          <p className="hint">{t("login.scopes")}</p>
        </div>
      </div>
      <img className="login-art" src="/abby.png" alt="" />
    </main>
  );
}
