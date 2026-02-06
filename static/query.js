const initQueryPage = () => {
  const queryKeyNameEl = qs("queryKeyName")
  const btnQueryEl = qs("btnQuery")
  const btnDeleteEl = qs("btnDelete")
  const btnUpdateEl = qs("btnUpdate")
  const btnQueryResetEl = qs("btnQueryReset")
  const queryRedisKeyEl = qs("queryRedisKey")
  const queryPersistEl = qs("queryPersist")
  const queryTtlEl = qs("queryTtl")
  const queryKeyNameEchoEl = qs("queryKeyNameEcho")
  const queryDataEl = qs("queryData")

  console.log("Query Page Initializing...", { queryKeyNameEl });

  if (typeof qs !== 'function') {
    console.error("Critical Error: ui_common.js not loaded, qs() is undefined.");
    alert("系统错误: 基础库未加载，请刷新页面重试。");
    return;
  }

  const toggleTtlState = () => {
    if (!queryPersistEl || !queryTtlEl) return
    const isPersist = queryPersistEl.value === "1"
    if (isPersist) {
      queryTtlEl.value = ""
      queryTtlEl.disabled = true
      queryTtlEl.placeholder = "持久化时不填"
    } else {
      queryTtlEl.disabled = false
      queryTtlEl.placeholder = "请输入TTL（秒）"
    }
  }

  const setQueryResult = ({ key_name = "", key = "", data = "", ttl = "", persist = "" } = {}) => {
    if (queryKeyNameEchoEl) queryKeyNameEchoEl.value = key_name ?? ""
    if (queryRedisKeyEl) queryRedisKeyEl.value = key ?? ""
    if (queryDataEl) queryDataEl.value = data ?? ""

    if (queryPersistEl) {
      if (persist === null || persist === undefined || persist === "") {
        queryPersistEl.value = "1" // Default
      } else {
        queryPersistEl.value = persist ? "1" : "0"
      }
    }
    
    toggleTtlState()

    if (queryTtlEl) {
      if (ttl === null || ttl === undefined || ttl === "") {
        queryTtlEl.value = ""
      } else {
        queryTtlEl.value = String(ttl)
      }
    }
  }

  const resetQuery = () => {
    if (queryKeyNameEl) queryKeyNameEl.value = ""
    setQueryResult()
  }

  const queryConfig = async () => {
    const key_name = (queryKeyNameEl.value || "").trim()
    console.log("Querying config for:", key_name);
    if (!key_name) {
      showToast({ ok: false, title: "失败", message: "key_name不能为空" })
      return
    }

    if (btnQueryEl) {
      btnQueryEl.disabled = true
      btnQueryEl.textContent = "查询中..."
    }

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
      if (btnQueryEl) {
        btnQueryEl.disabled = false
        btnQueryEl.textContent = "查询配置"
      }
    }
  }

  const updateConfig = async () => {
    const key_name = (queryKeyNameEchoEl.value || "").trim()
    if (!key_name) {
      showToast({ ok: false, title: "失败", message: "请先查询配置后再修改" })
      return
    }

    const data = queryDataEl.value
    const persistence_state = parseInt(queryPersistEl.value, 10)
    let timeout_time = null
    
    if (persistence_state === 0) {
      const ttlVal = queryTtlEl.value.trim()
      if (!ttlVal) {
        showToast({ ok: false, title: "失败", message: "非持久化配置必须填写TTL" })
        return
      }
      timeout_time = parseInt(ttlVal, 10)
      if (isNaN(timeout_time) || timeout_time <= 0) {
        showToast({ ok: false, title: "失败", message: "TTL必须为正整数" })
        return
      }
    }

    if (btnUpdateEl) {
      btnUpdateEl.disabled = true
      btnUpdateEl.textContent = "修改中..."
    }

    try {
      const payload = {
        key_name,
        data,
        persistence_state,
        timeout_time
      }

      const res = await fetch("/api/v1/configs/string", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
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
          showToast({ ok: true, title: "成功", message: "修改成功" })
          // Refresh data (which might have settled TTL etc)
          setQueryResult({ 
            key_name, 
            key: body.data.key, 
            data: data, 
            ttl: body.data.ttl, 
            persist: body.data.persist 
          })
        } else {
          showToast({ ok: false, title: `失败（errCode=${body.errCode}）`, message: body.errMsg || "修改失败" })
        }
      } else {
        showToast({ ok: res.ok, title: res.ok ? "成功" : "失败", message: "响应格式不符合约定" })
      }
    } catch (e) {
      showToast({ ok: false, title: "失败", message: String(e) })
    } finally {
      if (btnUpdateEl) {
        btnUpdateEl.disabled = false
        btnUpdateEl.textContent = "修改配置"
      }
    }
  }

  const deleteConfig = async () => {
    const key_name = (queryKeyNameEl.value || "").trim()
    if (!key_name) {
      showToast({ ok: false, title: "失败", message: "key_name不能为空" })
      return
    }

    showModal({
      title: "确认删除",
      content: `确定要删除配置 "${key_name}" 吗？此操作不可恢复。`,
      onConfirm: async () => {
        if (btnDeleteEl) {
          btnDeleteEl.disabled = true
          btnDeleteEl.textContent = "删除中..."
        }

        try {
          const res = await fetch(`/api/v1/configs/string?key_name=${encodeURIComponent(key_name)}`, { method: "DELETE" })
          const text = await res.text()
          let body
          try {
            body = JSON.parse(text)
          } catch {
            body = { errCode: 9999, errMsg: "响应不是JSON", data: { raw: text } }
          }

          if (typeof body?.errCode === "number") {
            if (body.errCode === 0) {
              setQueryResult() // Clear result
              if (queryKeyNameEl) queryKeyNameEl.value = "" // Clear input
              showToast({ ok: true, title: "成功", message: body?.data?.message || "删除成功" })
            } else {
              showToast({ ok: false, title: `失败（errCode=${body.errCode}）`, message: body.errMsg || "删除失败" })
            }
          } else {
            showToast({ ok: res.ok, title: res.ok ? "成功" : "失败", message: "响应格式不符合约定" })
          }
        } catch (e) {
          showToast({ ok: false, title: "失败", message: String(e) })
        } finally {
          if (btnDeleteEl) {
            btnDeleteEl.disabled = false
            btnDeleteEl.textContent = "删除配置"
          }
        }
      }
    })
  }

  initToast()
  initModal()
  setQueryResult()

  if (btnQueryEl) btnQueryEl.addEventListener("click", queryConfig)
  if (btnDeleteEl) btnDeleteEl.addEventListener("click", deleteConfig)
  if (btnUpdateEl) btnUpdateEl.addEventListener("click", updateConfig)
  if (btnQueryResetEl) btnQueryResetEl.addEventListener("click", resetQuery)
  if (queryPersistEl) queryPersistEl.addEventListener("change", toggleTtlState)

  // Check for URL params
  const urlParams = new URLSearchParams(window.location.search);
  const keyParam = urlParams.get("key");
  console.log("URL Params check:", { keyParam });
  
  if (keyParam && queryKeyNameEl) {
    queryKeyNameEl.value = keyParam;
    // Call queryConfig directly
    queryConfig();
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initQueryPage);
} else {
  initQueryPage();
}

