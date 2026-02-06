const qs = (id) => document.getElementById(id)

let toastTimer = null

const hideToast = () => {
  const toastEl = qs("toast")
  if (!toastEl) return
  if (toastTimer) {
    clearTimeout(toastTimer)
    toastTimer = null
  }
  toastEl.classList.remove("toast-visible")
  toastEl.classList.remove("toast-ok")
  toastEl.classList.remove("toast-error")
}

const showToast = ({ ok, title, message, durationMs = 2500 }) => {
  const toastEl = qs("toast")
  const toastTitleEl = qs("toastTitle")
  const toastMessageEl = qs("toastMessage")
  if (!toastEl || !toastTitleEl || !toastMessageEl) return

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

const initToast = () => {
  const toastCloseEl = qs("toastClose")
  if (toastCloseEl) toastCloseEl.addEventListener("click", hideToast)
}

/* Modal Logic */
let onConfirmCallback = null

const showModal = ({ title, content, onConfirm }) => {
  const modalOverlay = qs("modalOverlay")
  const modalTitle = qs("modalTitle")
  const modalBody = qs("modalBody")
  
  if (!modalOverlay || !modalTitle || !modalBody) return

  modalTitle.textContent = title
  modalBody.textContent = content
  onConfirmCallback = onConfirm
  
  modalOverlay.classList.add("visible")
}

const hideModal = () => {
  const modalOverlay = qs("modalOverlay")
  if (modalOverlay) modalOverlay.classList.remove("visible")
  onConfirmCallback = null
}

const initModal = () => {
  const btnCancel = qs("modalBtnCancel")
  const btnConfirm = qs("modalBtnConfirm")
  
  if (btnCancel) btnCancel.addEventListener("click", hideModal)
  if (btnConfirm) {
    btnConfirm.addEventListener("click", () => {
      if (onConfirmCallback) onConfirmCallback()
      hideModal()
    })
  }
}

