import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 50,
  duration: "30s",
};

export default function () {
  const payload = JSON.stringify({
    prompt: "Fictional product video ad for EDXSO",
    username: `loadtest_user_${__VU}`,
  });

  const params = {
    headers: {
      "Content-Type": "application/json",
    },
  };

  const res = http.post("http://localhost:5000/api/generate", payload, params);

  check(res, {
    "status is 202 or 402": (r) => r.status === 202 || r.status === 402,
  });

  sleep(1);
}
