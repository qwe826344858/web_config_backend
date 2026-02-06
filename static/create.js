const keyNameEl = qs("keyName")
const persistenceStateEl = qs("persistenceState")
const timeoutTimeEl = qs("timeoutTime")
const dataValueEl = qs("dataValue")
const btnCreateEl = qs("btnCreate")
const btnResetEl = qs("btnReset")

const buildPayload = () => {
  const key_name = (keyNameEl.value || "").trim()
  const persistence_state = Number.parseInt(persistenceStateEl.value, 10)
  const timeout_time_raw = timeoutTimeEl.value
  const timeout_time = timeout_time_raw ? Number.parseInt(timeout_time_raw, 10) : null
  const data = dataValueEl.value ?? ""

  return { key_name, persistence_state, timeout_time, data }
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
    showToast({ ok: false, title: "失败", message: "key_name不能为空" })
    return
  }
  if (payload.persistence_state !== 1) {
    if (!payload.timeout_time || payload.timeout_time <= 0) {
      showToast({ ok: false, title: "失败", message: "timeout_time必须为正整数" })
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
        showToast({ ok: true, title: "成功", message: body?.data?.message || "创建成功" })
      } else {
        showToast({ ok: false, title: `失败（errCode=${body.errCode}）`, message: body.errMsg || "创建失败" })
      }
    } else {
      showToast({ ok: res.ok, title: res.ok ? "成功" : "失败", message: "响应格式不符合约定" })
    }
  } catch (e) {
    showToast({ ok: false, title: "失败", message: String(e) })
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

initToast()
setDisabledByPersistence()

persistenceStateEl.addEventListener("change", setDisabledByPersistence)
btnCreateEl.addEventListener("click", createConfig)
btnResetEl.addEventListener("click", resetForm)

