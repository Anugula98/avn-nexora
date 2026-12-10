import fs from "node:fs";
import path from "node:path";
import { request as playwrightRequest, test as setup } from "@playwright/test";
import demo from "./fixtures/demo-users.json";
import { signInWithApi, type DemoUserKey } from "./support/helpers";

// Signs every demo user in once and saves the session, so specs reuse it instead of logging in
// again (login is rate limited to 5 attempts a minute per IP and email, as in production).
export const AUTH_DIR = path.join(__dirname, ".auth");

setup("sign in every demo user once", async ({ baseURL }) => {
  fs.mkdirSync(AUTH_DIR, { recursive: true });
  for (const key of Object.keys(demo.users) as DemoUserKey[]) {
    const context = await playwrightRequest.newContext({ baseURL });
    await signInWithApi(context, key);
    await context.storageState({ path: path.join(AUTH_DIR, `${key}.json`) });
    await context.dispose();
  }
});
