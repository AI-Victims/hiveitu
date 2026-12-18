/**
 * Multipart gövdeyi kurar (slides'taki kalıbın kopyası; feature iç dosyası import edilemez).
 * Üretilen tipte dosya alanı `string` görünür (OpenAPI `format: binary`), oysa gönderilen değer bir
 * `FormData`'dır. openapi-fetch `FormData`'yı olduğu gibi geçirir ve Content-Type yazmaz; boundary'li
 * başlığı tarayıcı ekler. Tip dönüşümü yalnızca burada yapılır.
 */
export function multipart<T>(fields: Record<string, string | Blob>): T {
  const form = new FormData();
  for (const [name, value] of Object.entries(fields)) form.append(name, value);
  return form as unknown as T;
}
