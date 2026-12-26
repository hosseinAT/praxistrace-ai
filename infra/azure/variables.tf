variable "prefix" {
  description = "Globally unique lowercase prefix for resource names"
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9]{5,14}$", var.prefix))
    error_message = "Use 6 to 15 lowercase letters or digits, starting with a letter."
  }
}

variable "location" {
  type        = string
  description = "Region with model capacity approved for this lab"
}

variable "models" {
  type = map(object({
    name     = string
    version  = string
    sku      = string
    capacity = number
  }))
  description = "Exactly two deployment keys, chat and embedding. Select versions and SKU from the lab subscription."
  validation {
    condition     = toset(keys(var.models)) == toset(["chat", "embedding"]) && alltrue([for m in values(var.models) : m.capacity >= 1 && m.version != "" && m.name != ""])
    error_message = "Both chat and embedding require a model, version and positive capacity."
  }
}

variable "image_tag" {
  description = "Empty during bootstrap. Set to a tested commit SHA after pushing the image to ACR."
  type        = string
  default     = ""
  validation {
    condition     = var.image_tag == "" || can(regex("^[0-9a-f]{40}$", var.image_tag))
    error_message = "Use the full commit SHA."
  }
}
