output "registry" { value = azurerm_container_registry.images.login_server }
output "knowledge_account" { value = azurerm_storage_account.data.name }
output "vault" { value = azurerm_key_vault.runtime.name }
output "app" { value = try(azurerm_container_app.api[0].name, null) }
output "group" { value = azurerm_resource_group.lab.name }
