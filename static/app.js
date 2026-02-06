const qs = (id) => document.getElementById(id)

const keyNameEl = qs("keyName")
const persistenceStateEl = qs("persistenceState")
const timeoutTimeEl = qs("timeoutTime")
const dataValueEl = qs("dataValue")
const btnCreateEl = qs("btnCreate")
const btnResetEl = qs("btnReset")

const queryKeyNameEl = qs("queryKeyName")
const btnQueryEl = qs("btnQuery")
const btnQueryResetEl = qs("btnQueryReset")
const queryRedisKeyEl = qs("queryRedisKey")
const queryPersistEl = qs("queryPersist")
const queryTtlEl = qs("queryTtl")
const queryKeyNameEchoEl = qs("queryKeyNameEcho")
const queryDataEl = qs("queryData")

const toastEl = qs("toast")
const toastTitleEl = qs("toastTitle")
const toastMessageEl = qs("toastMessage")
const toastCloseEl = qs("toastClose")

let toastTimer = null

const hideToast = () => {
  if (toastTimer) {
    clearTimeout(toastTimer)
    toastTimer = null
  }
  toastEl.classList.remove("toast-visible")
  toastEl.classList.remove("toast-ok")
  toastEl.classList.remove("toast-error")
}

const showToast = ({ ok, title, message, durationMs = 2500 }) => {
  if (toastTimer) {
    clearTimeout(toastTimer)
    toastTimer = null
  }
  toastTitleEl.textContent = title || (ok ? "成功" : "失败")
  toastMessageEl.textContent = message || ""
  toastEl.classList.remove("toast-ok")
  toastEl.classList.remove("toast-error")
  toastEl.classList.add(ok ? "toast-ok" : "toast-error")
  toastEl.classList.add("toast-visible")
  toastTimer = setTimeout(hideToast, durationMs)
}

const buildPayload = () => {
  const key_name = (keyNameEl.value || "").trim()
  const persistence_state = Number.parseInt(persistenceStateEl.value, 10)
  const timeout_time_raw = timeoutTimeEl.value
  const timeout_time = timeout_time_raw ? Number.parseInt(timeout_time_raw, 10) : null
  const data = dataValueEl.value ?? ""

  const payload = { key_name, persistence_state, timeout_time, data }
  return payload
}

const setDisabledByPersistence = () => {
  const persistence = Number.parseInt(persistenceStateEl.value, 10)
  if (persistence === 1) {
    timeoutTimeEl.disabled = true
    timeoutTimeEl.value = ""
  } else {
    timeoutTimeEl.disabled = false
  }
}

const createConfig = async () => {
  const payload = buildPayload()

  if (!payload.key_name) {
    const body = { errCode: 1001, errMsg: "key_name不能为空", data: {} }
    showToast({ ok: false, title: "失败", message: body.errMsg })
    return
  }
  if (payload.persistence_state !== 1) {
    if (!payload.timeout_time || payload.timeout_time <= 0) {
      const body = { errCode: 1003, errMsg: "timeout_time必须为正整数", data: {} }
      showToast({ ok: false, title: "失败", message: body.errMsg })
      return
    }
  }

  btnCreateEl.disabled = true
  btnCreateEl.textContent = "创建中..."

  try {
    const res = await fetch("/api/v1/configs/string", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    })
    const text = await res.text()
    let body
    try {
      body = JSON.parse(text)
    } catch {
      body = { errCode: 9999, errMsg: "响应不是JSON", data: { raw: text } }
    }
    if (typeof body?.errCode === "number") {
      if (body.errCode === 0) {
        showToast({ ok: true, title: "成功", message: body?.data?.message || "操作成功" })
      } else {
        showToast({ ok: false, title: `失败（errCode=${body.errCode}）`, message: body.errMsg || "操作失败" })
      }
    } else {
      showToast({ ok: res.ok, title: res.ok ? "成功" : "失败", message: "响应格式不符合约定" })
    }
  } catch (e) {
    const body = { errCode: 9999, errMsg: String(e), data: {} }
    showToast({ ok: false, title: "失败", message: body.errMsg })
  } finally {
    btnCreateEl.disabled = false
    btnCreateEl.textContent = "创建配置"
  }
}

const resetForm = () => {
  keyNameEl.value = ""
  persistenceStateEl.value = "1"
  timeoutTimeEl.value = ""
  dataValueEl.value = ""
  setDisabledByPersistence()
}

const setQueryResult = ({ key_name = "", key = "", data = "", ttl = "", persist = "" } = {}) => {
  queryKeyNameEchoEl.value = key_name ?? ""
  queryRedisKeyEl.value = key ?? ""
  queryDataEl.value = data ?? ""
  if (ttl === null || ttl === undefined || ttl === "") {
    queryTtlEl.value = ""
  } else {
    queryTtlEl.value = String(ttl)
  }
  if (persist === null || persist === undefined || persist === "") {
    queryPersistEl.value = ""
  } else {
    queryPersistEl.value = persist ? "是（永久）" : "否（有过期）"
  }
}

const resetQuery = () => {
  queryKeyNameEl.value = ""
  setQueryResult()
}

const queryConfig = async () => {
  const key_name = (queryKeyNameEl.value || "").trim()
  if (!key_name) {
    showToast({ ok: false, title: "失败", message: "key_name不能为空" })
    return
  }

  btnQueryEl.disabled = true
  btnQueryEl.textContent = "查询中..."

  try {
    const res = await fetch(`/api/v1/configs/string?key_name=${encodeURIComponent(key_name)}`, { method: "GET" })
    const text = await res.text()
    let body
    try {
      body = JSON.parse(text)
    } catch {
      body = { errCode: 9999, errMsg: "响应不是JSON", data: { raw: text } }
    }

    if (typeof body?.errCode === "number") {
      if (body.errCode === 0) {
        setQueryResult(body.data || {})
        showToast({ ok: true, title: "成功", message: "查询成功" })
      } else {
        setQueryResult()
        showToast({ ok: false, title: `失败（errCode=${body.errCode}）`, message: body.errMsg || "查询失败" })
      }
    } else {
      setQueryResult()
      showToast({ ok: res.ok, title: res.ok ? "成功" : "失败", message: "响应格式不符合约定" })
    }
  } catch (e) {
    setQueryResult()
    showToast({ ok: false, title: "失败", message: String(e) })
  } finally {
    btnQueryEl.disabled = false
    btnQueryEl.textContent = "查询配置"
  }
}

persistenceStateEl.addEventListener("change", setDisabledByPersistence)
btnCreateEl.addEventListener("click", createConfig)
btnResetEl.addEventListener("click", resetForm)
toastCloseEl.addEventListener("click", hideToast)
btnQueryEl.addEventListener("click", queryConfig)
btnQueryResetEl.addEventListener("click", resetQuery)

setDisabledByPersistence()
setQueryResult()
