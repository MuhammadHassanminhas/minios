import { toast } from "sonner";
import { ApiError } from "./api";

export function errorText(error: unknown) {
  return error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected";
}

export function announce(text: string) {
  if (text) {
    toast.error(text, { id: text });
  }
}
