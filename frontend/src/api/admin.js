import { apiClient } from "./client";

// UC07/UC08/UC09 - user management
export async function listUsers() {
  const { data } = await apiClient.get("/api/admin/users");
  return data;
}

export async function addUser({ fullName, email, role, password }) {
  const { data } = await apiClient.post("/api/admin/users", {
    full_name: fullName,
    email,
    role,
    password,
  });
  return data;
}

export async function deleteUser(userId) {
  await apiClient.delete(`/api/admin/users/${userId}`);
}

// UC10 - data sources / API keys
export async function listDataSources() {
  const { data } = await apiClient.get("/api/admin/data-sources");
  return data;
}

export async function configureDataSource({ providerName, apiKey, endpointUrl }) {
  const { data } = await apiClient.post("/api/admin/data-sources", {
    provider_name: providerName,
    api_key: apiKey,
    endpoint_url: endpointUrl,
  });
  return data;
}

// Admin search report: most looked-up stocks, daily activity, US vs Saudi, misses.
export async function getSearchReport(days = 30) {
  const { data } = await apiClient.get("/api/admin/insights/searches", { params: { days } });
  return data;
}
