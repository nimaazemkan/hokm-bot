/**
 * ─────────────────────────────────────────────────────────────
 *  پراکسی رایگان Cloudflare Worker برای API تلگرام
 *  ساخته‌شده برای «باشگاه حکم بازان میانه» — نیما آزمکان
 *
 *  این فایل ربات را میزبانی نمی‌کند؛ فقط باعث می‌شود ربات تو
 *  بدون VPN و بدون فیلترینگ به api.telegram.org وصل شود.
 *
 *  ── روش استفاده ──
 *  ۱) برو به https://dash.cloudflare.com  (ثبت‌نام فقط با ایمیل، بدون کارت)
 *  ۲) از منوی چپ: Compute (Workers) → Create → Worker
 *  ۳) یک اسم بده، مثلاً: hokm-tg
 *  ۴) Deploy بزن، بعد Edit code و کل این فایل را جای کد نمونه بچسبان
 *  ۵) Deploy again
 *  ۶) آدرسی شبیه این می‌گیری:  https://hokm-tg.USERNAME.workers.dev
 *  ۷) در فایل .env پروژه بنویس:
 *         API_BASE_URL=https://hokm-tg.USERNAME.workers.dev
 *  ۸) ربات را اجرا کن. تمام — دیگر VPN لازم نیست.
 *
 *  سهمیه‌ی رایگان: ۱۰۰٬۰۰۰ درخواست در روز
 *  (یک ربات کوچک حدود ۳٬۰۰۰ درخواست در روز مصرف می‌کند)
 * ─────────────────────────────────────────────────────────────
 */

// اگر می‌خواهی فقط ربات خودت از این پراکسی استفاده کند،
// شناسه‌ی عددی ربات را اینجا بگذار (مثلاً 9220053150).
// اگر خالی باشد، هر رباتی می‌تواند رد شود.
const ALLOWED_BOT_ID = "";

const TELEGRAM = "https://api.telegram.org";

export default {
  async fetch(request) {
    const url = new URL(request.url);

    // ریشه را برای تست سلامت برگردان
    if (url.pathname === "/" || url.pathname === "") {
      return new Response(
        "Hokm bot proxy is alive ✅\n" +
        "Set API_BASE_URL to this address in your .env file.",
        { status: 200, headers: { "content-type": "text/plain; charset=utf-8" } }
      );
    }

    // دو نوع مسیر باید پشتیبانی شود:
    //   /bot<TOKEN>/<method>        → درخواست‌های API
    //   /file/bot<TOKEN>/<path>     → دانلود فایل (عکس پروفایل برای پوستر و کارت)
    const m = url.pathname.match(/^\/(?:file\/)?bot([^/]+)\//);
    if (!m) {
      return new Response(`{"ok":false,"description":"bad path"}`, {
        status: 400,
        headers: { "content-type": "application/json" },
      });
    }

    // محدود کردن به ربات مشخص (اختیاری)
    if (ALLOWED_BOT_ID && !m[1].startsWith(ALLOWED_BOT_ID + ":")) {
      return new Response(`{"ok":false,"description":"unauthorized bot"}`, {
        status: 403,
        headers: { "content-type": "application/json" },
      });
    }

    const target = TELEGRAM + url.pathname + url.search;

    const init = {
      method: request.method,
      headers: request.headers,
      // بدنه‌ی درخواست (از جمله آپلود عکس/ویدیو) بدون تغییر رد می‌شود
      body: ["GET", "HEAD"].includes(request.method) ? null : request.body,
      redirect: "follow",
    };

    try {
      const resp = await fetch(new Request(target, init));
      // هدرهای پاسخ را عیناً برمی‌گردانیم
      return new Response(resp.body, {
        status: resp.status,
        headers: resp.headers,
      });
    } catch (e) {
      return new Response(
        JSON.stringify({ ok: false, description: "proxy error: " + e.message }),
        { status: 502, headers: { "content-type": "application/json" } }
      );
    }
  },
};
