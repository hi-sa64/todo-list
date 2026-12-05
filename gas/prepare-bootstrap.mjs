import { randomBytes } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";

const secret = randomBytes(24).toString("base64url");
writeFileSync("gas/.secret", secret);
const code = readFileSync("gas/Code.gs", "utf8");
const extra = `
function setupSecret() {
  PropertiesService.getScriptProperties().setProperty("SECRET", ${JSON.stringify(secret)});
}
`;
writeFileSync("gas/.bootstrap.gs", `${code}${extra}`);
