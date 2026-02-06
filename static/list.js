document.addEventListener("DOMContentLoaded", () => {
  const keywordInput = document.getElementById("keyword");
  const btnSearch = document.getElementById("btnSearch");
  const tableBody = document.getElementById("tableBody");
  const btnPrev = document.getElementById("btnPrev");
  const btnNext = document.getElementById("btnNext");
  const pageInfo = document.getElementById("pageInfo");
  
  // Modal elements
  const modalOverlay = document.getElementById("modalOverlay");
  const modalBtnClose = document.getElementById("modalBtnClose");
  const modalKey = document.getElementById("modalKey");
  const modalDbHash = document.getElementById("modalDbHash");
  const modalRedisHash = document.getElementById("modalRedisHash");
  const modalContent = document.getElementById("modalContent");
  const modalRedisContent = document.getElementById("modalRedisContent");

  let currentPage = 1;
  let pageSize = 10;
  let totalItems = 0;

  // Load initial data
  loadList();

  // Event Listeners
  btnSearch.addEventListener("click", () => {
    currentPage = 1;
    loadList();
  });

  keywordInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      currentPage = 1;
      loadList();
    }
  });

  btnPrev.addEventListener("click", () => {
    if (currentPage > 1) {
      currentPage--;
      loadList();
    }
  });

  btnNext.addEventListener("click", () => {
    const maxPage = Math.ceil(totalItems / pageSize);
    if (currentPage < maxPage) {
      currentPage++;
      loadList();
    }
  });

  async function loadList() {
    const keyword = keywordInput.value.trim();
    let url = `/api/v1/configs/list?page=${currentPage}&page_size=${pageSize}`;
    if (keyword) {
      url += `&keyword=${encodeURIComponent(keyword)}`;
    }

    try {
      btnSearch.disabled = true;
      const res = await fetch(url);
      const data = await res.json();

      if (data.errCode === 0) {
        renderTable(data.data.items);
        updatePagination(data.data.total);
      } else {
        showToast("Error", data.errMsg || "加载列表失败");
      }
    } catch (err) {
      showToast("Error", "网络请求失败: " + err.message);
    } finally {
      btnSearch.disabled = false;
    }
  }

  function renderTable(items) {
    tableBody.innerHTML = "";
    if (!items || items.length === 0) {
      tableBody.innerHTML = `<tr><td colspan="4" style="text-align: center; color: var(--muted);">暂无数据</td></tr>`;
      return;
    }

    items.forEach(item => {
      const tr = document.createElement("tr");
      
      const status = item.verification.status;
      let statusClass = "status-error";
      let statusText = status;
      
      if (status === "consistent") {
        statusClass = "status-consistent";
        statusText = "一致";
      } else if (status === "redis_missing") {
        statusText = "Redis缺失";
      } else if (status === "hash_mismatch") {
        statusText = "哈希不匹配";
      } else if (status === "content_mismatch") {
        statusText = "内容不匹配";
      }

      tr.innerHTML = `
        <td>${item.id}</td>
        <td>${item.redis_key}</td>
        <td><span class="status-badge ${statusClass}">${statusText}</span></td>
        <td>
            <button class="button detail-btn" style="padding: 4px 8px; font-size: 12px;">详情</button>
        </td>
      `;
      
      // Store item data for detail view
      tr.dataset.item = JSON.stringify(item);
      
      const btn = tr.querySelector(".detail-btn");
      btn.onclick = () => openDetail(item);

      tableBody.appendChild(tr);
    });
  }

  function updatePagination(total) {
    totalItems = total;
    const maxPage = Math.max(1, Math.ceil(total / pageSize));
    pageInfo.textContent = `第 ${currentPage} / ${maxPage} 页 (共 ${total} 条)`;
    
    btnPrev.disabled = currentPage <= 1;
    btnNext.disabled = currentPage >= maxPage;
  }

  function openDetail(item) {
    // The prefix is handled by backend now, item.redis_key is already the key_name (without prefix)
    const keyName = item.redis_key;
    
    // Redirect to query page with key param
    window.location.href = `/ui/query?key=${encodeURIComponent(keyName)}`;
  }
});
