resource "azurerm_container_app_environment" "lab" {
  name                = "${var.prefix}-env"
  location            = var.location
  resource_group_name = azurerm_resource_group.lab.name
}

resource "azurerm_container_app" "api" {
  count                        = var.image_tag == "" ? 0 : 1
  name                         = "${var.prefix}-api"
  container_app_environment_id = azurerm_container_app_environment.lab.id
  resource_group_name          = azurerm_resource_group.lab.name
  revision_mode                = "Single"
  depends_on                   = [azurerm_role_assignment.runtime, azurerm_cognitive_deployment.models]

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.api.id]
  }
  registry {
    server   = azurerm_container_registry.images.login_server
    identity = azurerm_user_assigned_identity.api.id
  }
  ingress {
    external_enabled           = false
    allow_insecure_connections = false
    target_port                = 8040
    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }
  template {
    min_replicas = 1
    max_replicas = 1
    container {
      name   = "api"
      image  = "${azurerm_container_registry.images.login_server}/praxistrace:${var.image_tag}"
      cpu    = 0.5
      memory = "1Gi"
      dynamic "env" {
        for_each = {
          PT_MODE           = "protected"
          PT_ALLOW_CLOUD    = "true"
          PT_ENCODER        = "azure"
          PT_GENERATOR      = "azure"
          PT_CLIENT_ID      = azurerm_user_assigned_identity.api.client_id
          PT_VAULT_URL      = azurerm_key_vault.runtime.vault_uri
          PT_BLOB_URL       = azurerm_storage_account.data.primary_blob_endpoint
          PT_AZURE_ENDPOINT = "https://${azurerm_cognitive_account.llm.custom_subdomain_name}.openai.azure.com"
        }
        content {
          name  = env.key
          value = env.value
        }
      }
      readiness_probe {
        transport               = "HTTP"
        port                    = 8040
        path                    = "/healthz"
        interval_seconds        = 10
        failure_count_threshold = 6
      }
    }
  }
}
