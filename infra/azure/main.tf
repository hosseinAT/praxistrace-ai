data "azurerm_client_config" "current" {}

resource "azurerm_resource_group" "lab" {
  name     = "${var.prefix}-lab"
  location = var.location
  tags     = { workload = "praxistrace", data = "synthetic" }
}

resource "azurerm_user_assigned_identity" "api" {
  name                = "${var.prefix}-workload"
  location            = var.location
  resource_group_name = azurerm_resource_group.lab.name
}

resource "azurerm_container_registry" "images" {
  name                = "${var.prefix}images"
  resource_group_name = azurerm_resource_group.lab.name
  location            = var.location
  sku                 = "Basic"
  admin_enabled       = false
}

resource "azurerm_storage_account" "data" {
  name                            = "${var.prefix}docs"
  resource_group_name             = azurerm_resource_group.lab.name
  location                        = var.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  shared_access_key_enabled       = false
  allow_nested_items_to_be_public = false
  https_traffic_only_enabled      = true
}

resource "azurerm_storage_container" "knowledge" {
  name                  = "knowledge"
  storage_account_id    = azurerm_storage_account.data.id
  container_access_type = "private"
}

resource "azurerm_key_vault" "runtime" {
  name                       = "${var.prefix}-vault"
  location                   = var.location
  resource_group_name        = azurerm_resource_group.lab.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  purge_protection_enabled   = true
  soft_delete_retention_days = 7
}

resource "azurerm_cognitive_account" "llm" {
  name                  = "${var.prefix}-ai"
  location              = var.location
  resource_group_name   = azurerm_resource_group.lab.name
  kind                  = "OpenAI"
  sku_name              = "S0"
  custom_subdomain_name = "${var.prefix}-ai"
  local_auth_enabled    = false
}

resource "azurerm_cognitive_deployment" "models" {
  for_each             = var.models
  name                 = each.key
  cognitive_account_id = azurerm_cognitive_account.llm.id
  model {
    format  = "OpenAI"
    name    = each.value.name
    version = each.value.version
  }
  sku {
    name     = each.value.sku
    capacity = each.value.capacity
  }
}

locals {
  permissions = {
    image  = { scope = azurerm_container_registry.images.id, role = "AcrPull" }
    source = { scope = "${azurerm_storage_account.data.id}/blobServices/default/containers/${azurerm_storage_container.knowledge.name}", role = "Storage Blob Data Reader" }
    secret = { scope = azurerm_key_vault.runtime.id, role = "Key Vault Secrets User" }
    model  = { scope = azurerm_cognitive_account.llm.id, role = "Cognitive Services OpenAI User" }
  }
}

resource "azurerm_role_assignment" "runtime" {
  for_each                         = local.permissions
  scope                            = each.value.scope
  role_definition_name             = each.value.role
  principal_id                     = azurerm_user_assigned_identity.api.principal_id
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
}
