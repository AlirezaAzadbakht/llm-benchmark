"""Stdlib OpenAI-compatible client: chat (plain + streamed with timings) and the Responses API."""
import http.client, json, re, socket, time, urllib.error, urllib.request

# Endpoints live on the box or LAN: ignore HTTP(S)_PROXY so requests don't detour through a proxy.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_THINK = re.compile(r"<think>.*?(</think>|$)", re.S)


class APIError(Exception):
    def __init__(self, status, body):
        super().__init__("HTTP %s: %s" % (status, body[:500]))
        self.status, self.body = status, body


class AccountError(Exception):
    """Billing / auth / permission failure (401, 402, 403): says nothing about the model, so never scored."""


def strip_think(text):
    """Drop reasoning a model put in the content (<think>…</think>, or a bare leading …</think>)."""
    if not text:
        return ""
    text = _THINK.sub("", text)
    if "</think>" in text:
        text = text.split("</think>")[-1]
    return text.strip()


def sse(resp):
    """Yield parsed JSON objects from a server-sent-events response."""
    for raw in resp:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            return
        try:
            yield json.loads(data)
        except ValueError:
            continue


class Client:
    def __init__(self, url, model=None, api_key=None, extra_body=None, timeout=3600, sem=None):
        self.url = url.rstrip("/")
        self.root = re.sub(r"/v1$", "", self.url)
        self.model, self.api_key, self.timeout, self.sem = model, api_key, timeout, sem
        self.extra = extra_body or {}

    def _open(self, url, body=None, timeout=None):
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            return _opener.open(req, timeout=timeout or self.timeout)
        except urllib.error.HTTPError as e:
            raise APIError(e.code, e.read().decode("utf-8", "replace"))

    def _call(self, fn, retries=3):
        """Run fn under the shared request cap; retry transport errors, 429 and 5xx (4xx are answers)."""
        for i in range(retries + 1):
            if self.sem:
                self.sem.acquire()
            try:
                return fn()
            except APIError as e:
                if e.status in (401, 402, 403):
                    raise AccountError(str(e))
                if e.status != 429 and e.status < 500 or i == retries:
                    raise
            except (urllib.error.URLError, socket.timeout, ConnectionError, OSError, http.client.HTTPException):  # IncompleteRead: cut mid-reply
                if i == retries:
                    raise
            finally:
                if self.sem:
                    self.sem.release()
            time.sleep(2 * (i + 1))

    def get(self, path, root=False):
        def fn():
            with self._open((self.root if root else self.url) + path, timeout=30) as r:
                return json.loads(r.read())
        return self._call(fn, retries=0)

    def post(self, path, body):
        def fn():
            with self._open(self.url + path, body) as r:
                return json.loads(r.read())
        return self._call(fn)

    def _body(self, messages, kw):
        body = {"model": self.model, "messages": messages, "temperature": 0}
        body.update(self.extra)
        body.update(kw)
        return body

    def chat(self, messages, **kw):
        """Non-streamed chat. Returns {text, reasoning, tool_calls, finish, usage, raw_text, seconds}.
        seconds = the request alone, not the wait for a free slot under the shared cap."""
        body, took = self._body(messages, kw), []

        def fn():
            t0 = time.perf_counter()
            with self._open(self.url + "/chat/completions", body) as resp:
                out = json.loads(resp.read())
            took.append(time.perf_counter() - t0)
            return out
        r = self._call(fn)
        ch = (r.get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        raw = msg.get("content") or ""
        if isinstance(raw, list):  # some servers return content parts
            raw = "".join(p.get("text", "") for p in raw if isinstance(p, dict))
        return {"text": strip_think(raw), "raw_text": raw,
                "reasoning": msg.get("reasoning_content") or msg.get("reasoning") or "",
                "tool_calls": msg.get("tool_calls") or [], "finish": ch.get("finish_reason"),
                "usage": r.get("usage") or {}, "seconds": took[-1]}

    def stream_chat(self, messages, retries=0, **kw):
        """Streamed chat with timings and reassembled tool calls. ttft = first token of any kind (reasoning or content).
        retries=0 by default: perf must not hide a failed request behind a retry."""
        body = self._body(messages, kw)
        body["stream"] = True
        body.setdefault("stream_options", {"include_usage": True})

        def fn():
            t0 = time.perf_counter()
            first = last = None
            chunks, text, usage, stall, calls, finish, rchars = 0, [], {}, 0.0, {}, None, 0
            with self._open(self.url + "/chat/completions", body) as resp:
                for ev in sse(resp):
                    if ev.get("usage"):
                        usage = ev["usage"]
                    for ch in ev.get("choices") or []:
                        d = ch.get("delta") or {}
                        finish = ch.get("finish_reason") or finish
                        for tc in d.get("tool_calls") or []:  # fragments: id and name once, arguments in pieces
                            c = calls.setdefault(tc.get("index", 0), {"id": None, "type": "function", "function": {"name": "", "arguments": ""}})
                            c["id"] = tc.get("id") or c["id"]
                            f = tc.get("function") or {}
                            c["function"]["name"] += f.get("name") or ""
                            c["function"]["arguments"] += f.get("arguments") or ""
                        think = d.get("reasoning_content") or d.get("reasoning") or ""
                        rchars += len(think) if isinstance(think, str) else 0
                        piece = (d.get("content") or "") + (think if isinstance(think, str) else "")
                        if piece or d.get("tool_calls"):
                            chunks += 1
                            now = time.perf_counter()
                            first = first or now
                            stall = max(stall, now - (last or now))  # longest pause mid-reply: other users' prefills block it
                            last = now
                            text.append(d.get("content") or "")
            t1 = time.perf_counter()
            ctoks = usage.get("completion_tokens") or chunks
            first = first or t1
            tps = (ctoks - 1) / (t1 - first) if ctoks > 1 and t1 > first else None
            # Faster than any real decoder: the server (often a gateway) buffered the reply and sent it in one burst.
            # Then the honest per-user rate is tokens over the whole request time.
            burst = tps is not None and tps > 5000
            return {"ttft": first - t0, "total": t1 - t0, "completion_tokens": ctoks,
                    "prompt_tokens": usage.get("prompt_tokens"), "counted": "usage" if usage else "chunks",
                    "decode_tps": ctoks / (t1 - t0) if burst else tps, "burst": burst, "stall": stall,
                    "text": strip_think("".join(text)), "tool_calls": [calls[k] for k in sorted(calls)], "finish": finish,
                    "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"), "reasoning_chars": rchars}
        return self._call(fn, retries=retries)

    def responses(self, body, stream=False):
        """POST /v1/responses. Streamed: returns {response, events} built from the SSE events."""
        body = dict(body, model=self.model)
        if not stream:
            return self.post("/responses", body)
        body["stream"] = True

        def fn():
            events, items, final = [], [], None
            with self._open(self.url + "/responses", body) as resp:
                for ev in sse(resp):
                    events.append(ev.get("type"))
                    if ev.get("type") == "response.output_item.done":
                        items.append(ev.get("item"))
                    if ev.get("type") in ("response.completed", "response.incomplete", "response.failed"):
                        final = ev.get("response")
            final = final or {}
            if not final.get("output"):
                final["output"] = [i for i in items if i]
            return {"response": final, "events": events}
        return self._call(fn)


def output_text(resp):
    """Concatenated assistant text of a Responses API response object."""
    out = []
    for it in resp.get("output") or []:
        if it.get("type") == "message":
            for c in it.get("content") or []:
                if c.get("type") in ("output_text", "text"):
                    out.append(c.get("text") or "")
    return strip_think("".join(out))
