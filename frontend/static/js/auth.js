"use strict";

const form = document.getElementById("login-form");
const status = document.getElementById("auth-status");

function getCookie(name) {
  const cookie = document.cookie.split("; ").find(value => value.startsWith(name + "="));
  return cookie ? decodeURIComponent(cookie.split("=").slice(1).join("=")) : "";
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  status.textContent = "Iniciando sesión...";
  try {
    const response = await fetch("/api/auth/login/", {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCookie("csrftoken")
      },
      body: JSON.stringify({
        username: document.getElementById("username").value,
        password: document.getElementById("password").value
      })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Credenciales inválidas");
    location.href = "/dashboard/";
  } catch (error) {
    status.textContent = error.message;
  }
});
