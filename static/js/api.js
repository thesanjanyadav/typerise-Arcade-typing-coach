/* Lightweight API client for TypeRise */
window.TypeRiseAPI = (() => {
  async function request(url, options = {}) {
    const config = {
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    };
    const res = await fetch(url, config);
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = { detail: text || "Unexpected server response." };
    }

    if (!res.ok) {
      let message = "Something went wrong.";
      if (data) {
        if (typeof data.detail === "string") {
          message = data.detail;
        } else if (Array.isArray(data.detail) && data.detail.length > 0) {
          message = data.detail[0].msg || message;
        }
      }
      const err = new Error(message);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  return {
    getSession: () => request("/api/auth/session"),
    signup: (payload) => request("/api/auth/signup", { method: "POST", body: JSON.stringify(payload) }),
    login: (payload) => request("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),
    logout: () => request("/api/auth/logout", { method: "POST" }),

    getRandomPassage: (excludeId) =>
      request(`/api/typing/passages/random${excludeId ? `?exclude_id=${excludeId}` : ""}`),
    submitAttempt: (payload) =>
      request("/api/typing/attempts", { method: "POST", body: JSON.stringify(payload) }),
    getHistory: () => request("/api/typing/history"),

    getStoreProducts: () => request("/api/store/products"),
    purchaseProduct: (productId) =>
      request("/api/store/purchase", { method: "POST", body: JSON.stringify({ product_id: productId }) }),
    getMyOrders: () => request("/api/store/orders"),

    getProConfig: () => request("/api/payments/config"),
    getMyPayments: () => request("/api/payments/my"),
    submitPayment: (payload) =>
      request("/api/payments", { method: "POST", body: JSON.stringify(payload) }),

    getAdminPayments: (statusFilter = "all") =>
      request(`/api/admin/payments?status_filter=${encodeURIComponent(statusFilter)}`),
    approvePayment: (paymentId) =>
      request(`/api/admin/payments/${paymentId}/approve`, { method: "POST" }),
    rejectPayment: (paymentId, reason) =>
      request(`/api/admin/payments/${paymentId}/reject`, {
        method: "POST",
        body: JSON.stringify({ reason: reason || null }),
      }),
  };
})();
