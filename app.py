# -*- coding: utf-8 -*-
"""
APP TÍNH TIỀN QUÁN TRÀ SỮA - Streamlit
Chạy:  streamlit run app.py
"""
import base64
import html
import json
import mimetypes
import re
import textwrap
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Asia/Ho_Chi_Minh")
except Exception:  # thiếu tzdata
    TZ = timezone(timedelta(hours=7))

# ----------------------------------------------------------------------------
# CẤU HÌNH
# ----------------------------------------------------------------------------
st.set_page_config(page_title="Quán Trà Sữa - Tính tiền", page_icon="🧋", layout="wide")

DATA_FILE = Path(__file__).with_name("menu.json")
IMG_DIR = Path(__file__).with_name("images")  # ảnh tải lên từ máy

# Phụ thu theo size (giá nước trong menu là giá size S)
SIZES = {"S": 0, "M": 5000, "L": 10000}
SUGAR_OPTIONS = ["0%", "30%", "50%", "70%", "100%"]
ICE_OPTIONS = ["Không đá", "Ít đá", "Đá vừa", "Nhiều đá", "Đá riêng"]

DEFAULT_MENU = {
    "drinks": [
        {"name": "Trà sữa trân châu", "price": 30000, "image": ""},
        {"name": "Hồng trà sữa", "price": 28000, "image": ""},
        {"name": "Trà sữa matcha", "price": 35000, "image": ""},
        {"name": "Sữa tươi trân châu đường đen", "price": 38000, "image": ""},
        {"name": "Trà đào cam sả", "price": 35000, "image": ""},
        {"name": "Trà vải", "price": 32000, "image": ""},
        {"name": "Trà chanh", "price": 22000, "image": ""},
        {"name": "Cà phê sữa", "price": 25000, "image": ""},
    ],
    "toppings": [
        {"name": "Trân châu đen", "price": 5000},
        {"name": "Trân châu trắng", "price": 5000},
        {"name": "Pudding", "price": 7000},
        {"name": "Thạch dừa", "price": 5000},
        {"name": "Thạch trái cây", "price": 5000},
        {"name": "Sương sáo", "price": 5000},
        {"name": "Kem cheese", "price": 10000},
    ],
}


# ----------------------------------------------------------------------------
# HÀM TIỆN ÍCH
# ----------------------------------------------------------------------------
def vnd(n) -> str:
    """25000 -> 25.000đ"""
    return f"{int(round(n)):,}".replace(",", ".") + "đ"


def clean_str(v) -> str:
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    return str(v).strip()


def clean_int(v) -> int:
    try:
        if pd.isna(v):
            return 0
        return max(0, int(v))
    except (TypeError, ValueError):
        return 0


def load_menu() -> dict:
    if DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if data.get("drinks") and "toppings" in data:
                return data
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_MENU))


def save_menu(menu: dict) -> None:
    DATA_FILE.write_text(json.dumps(menu, ensure_ascii=False, indent=2), encoding="utf-8")


def df_to_records(df: pd.DataFrame, with_image: bool) -> list:
    out = []
    for r in df.to_dict("records"):
        name = clean_str(r.get("name"))
        if not name:
            continue
        item = {"name": name, "price": clean_int(r.get("price"))}
        if with_image:
            item["image"] = clean_str(r.get("image"))
        out.append(item)
    return out


def drink_emoji(name: str) -> str:
    n = (name or "").lower()
    if "cà phê" in n or "cafe" in n or "coffee" in n:
        return "☕"
    if "matcha" in n:
        return "🍵"
    if "chanh" in n:
        return "🍋"
    if "đào" in n:
        return "🍑"
    if "vải" in n:
        return "🍒"
    return "🧋"


def slugify(name: str) -> str:
    n = unicodedata.normalize("NFD", name.lower().replace("đ", "d"))
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", n).strip("-") or "drink"


def resolve_image_src(url: str) -> str:
    """Link http(s) giữ nguyên; đường dẫn file trong thư mục images/ -> data URI."""
    url = (url or "").strip()
    if not url:
        return ""
    if url.lower().startswith(("http://", "https://", "data:")):
        return url
    path = Path(__file__).with_name(url)
    if path.is_file():
        mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()
    return ""


def img_html(url: str, height: int = 140, name: str = "") -> str:
    """Ảnh đồng đều kích thước; nếu chưa có ảnh (hoặc link lỗi) thì hiện ô emoji."""
    emoji = drink_emoji(name)
    box = (
        f'width:100%;height:{height}px;border-radius:10px;background:#f3e5d8;'
        f'display:flex;align-items:center;justify-content:center;font-size:48px;'
    )
    src = resolve_image_src(url)
    if src:
        safe = html.escape(src, quote=True)
        return (
            f'<div style="{box}overflow:hidden;position:relative;">{emoji}'
            f'<img src="{safe}" referrerpolicy="no-referrer" '
            f'style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;" '
            f'onerror="this.style.display=\'none\'"></div>'
        )
    return f'<div style="{box}">{emoji}</div>'


def now_str() -> datetime:
    return datetime.now(TZ)


# ----------------------------------------------------------------------------
# TẠO HÓA ĐƠN (HTML + TEXT)
# ----------------------------------------------------------------------------
def build_bill_html(b: dict, with_print_button: bool = False) -> str:
    e = html.escape
    rows = ""
    for it in b["items"]:
        tops = ", ".join(it["toppings"]) if it["toppings"] else ""
        detail = f"Đường {e(it['sugar'])} | Đá {e(it['ice'])}"
        if tops:
            detail += f"<br>+ {e(tops)}"
        if it.get("note"):
            detail += f"<br>Ghi chú: {e(it['note'])}"
        rows += (
            "<tr>"
            f"<td class='l'><b>{e(it['name'])}</b> ({e(it['size'])})"
            f"<div class='d'>{detail}</div></td>"
            f"<td class='c'>{it['qty']}</td>"
            f"<td class='r'>{vnd(it['unit_price'] * it['qty'])}</td>"
            "</tr>"
        )

    extra = ""
    if b["discount"] > 0:
        extra += f"<tr><td colspan='2'>Giảm giá ({b['discount_pct']}%)</td><td class='r'>-{vnd(b['discount'])}</td></tr>"
    if b["vat"] > 0:
        extra += f"<tr><td colspan='2'>VAT ({b['vat_pct']}%)</td><td class='r'>{vnd(b['vat'])}</td></tr>"

    paid = ""
    if b["paid"] > 0:
        paid = (
            f"<tr><td colspan='2'>Khách đưa</td><td class='r'>{vnd(b['paid'])}</td></tr>"
            f"<tr><td colspan='2'>Tiền thối</td><td class='r'>{vnd(b['change'])}</td></tr>"
        )

    customer = f"<div>Khách hàng: {e(b['customer'])}</div>" if b["customer"] else ""
    print_btn = (
        "<div class='no-print' style='text-align:center;margin:10px'>"
        "<button onclick='window.print()' style='padding:8px 18px;font-size:15px;cursor:pointer'>"
        "🖨️ In hóa đơn</button></div>"
        if with_print_button
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<title>Hóa đơn {e(b['no'])}</title>
<style>
  @page {{ size: 80mm auto; margin: 3mm; }}
  body {{ font-family: 'Courier New', monospace; font-size: 12px; color:#000;
         width: 72mm; margin: 0 auto; padding: 4px; background:#fff; }}
  h2 {{ text-align:center; margin:4px 0; font-size:16px; }}
  .center {{ text-align:center; }}
  table {{ width:100%; border-collapse:collapse; }}
  th {{ border-top:1px dashed #000; border-bottom:1px dashed #000; padding:3px 0; font-size:12px; }}
  td {{ padding:3px 0; vertical-align:top; }}
  .l {{ text-align:left; }} .c {{ text-align:center; width:24px; }} .r {{ text-align:right; white-space:nowrap; }}
  .d {{ font-size:10.5px; color:#333; }}
  .total td {{ border-top:1px dashed #000; font-size:14px; font-weight:bold; padding-top:5px; }}
  hr {{ border:0; border-top:1px dashed #000; margin:6px 0; }}
  @media print {{ .no-print {{ display:none; }} }}
</style></head>
<body>
  {print_btn}
  <h2>{e(b['shop'])}</h2>
  <div class="center">{e(b['address'])}</div>
  <div class="center">ĐT: {e(b['phone'])}</div>
  <hr>
  <div class="center"><b>HÓA ĐƠN THANH TOÁN</b></div>
  <div>Số HĐ: {e(b['no'])}</div>
  <div>Ngày: {e(b['time'])}</div>
  <div>Thu ngân: {e(b['cashier'])}</div>
  {customer}
  <table>
    <tr><th class="l">Món</th><th>SL</th><th class="r">T.Tiền</th></tr>
    {rows}
    <tr><td colspan="2" style="border-top:1px dashed #000">Tạm tính</td>
        <td class="r" style="border-top:1px dashed #000">{vnd(b['subtotal'])}</td></tr>
    {extra}
    <tr class="total"><td colspan="2">TỔNG CỘNG</td><td class="r">{vnd(b['total'])}</td></tr>
    {paid}
  </table>
  <hr>
  <div class="center">Cảm ơn quý khách - Hẹn gặp lại!</div>
</body></html>"""


def build_bill_text(b: dict, width: int = 40) -> str:
    L = []
    line = "-" * width
    L += [b["shop"].center(width), b["address"].center(width), f"ĐT: {b['phone']}".center(width), line]
    L += ["HÓA ĐƠN THANH TOÁN".center(width), f"Số HĐ : {b['no']}", f"Ngày  : {b['time']}",
          f"Thu ngân: {b['cashier']}"]
    if b["customer"]:
        L.append(f"Khách hàng: {b['customer']}")
    L.append(line)
    for it in b["items"]:
        L += textwrap.wrap(f"{it['qty']} x {it['name']} ({it['size']})", width)
        L += textwrap.wrap(f"Đường {it['sugar']} | Đá {it['ice']}", width, initial_indent="  ", subsequent_indent="  ")
        if it["toppings"]:
            L += textwrap.wrap("+ " + ", ".join(it["toppings"]), width, initial_indent="  ", subsequent_indent="    ")
        if it.get("note"):
            L += textwrap.wrap("Ghi chú: " + it["note"], width, initial_indent="  ", subsequent_indent="    ")
        L.append(vnd(it["unit_price"] * it["qty"]).rjust(width))
    L.append(line)

    def row(label, value):
        return f"{label}{value.rjust(width - len(label))}"

    L.append(row("Tạm tính:", vnd(b["subtotal"])))
    if b["discount"] > 0:
        L.append(row(f"Giảm giá ({b['discount_pct']}%):", "-" + vnd(b["discount"])))
    if b["vat"] > 0:
        L.append(row(f"VAT ({b['vat_pct']}%):", vnd(b["vat"])))
    L.append(row("TỔNG CỘNG:", vnd(b["total"])))
    if b["paid"] > 0:
        L.append(row("Khách đưa:", vnd(b["paid"])))
        L.append(row("Tiền thối:", vnd(b["change"])))
    L += [line, "Cảm ơn quý khách - Hẹn gặp lại!".center(width)]
    return "\n".join(L)


# ----------------------------------------------------------------------------
# SESSION STATE
# ----------------------------------------------------------------------------
if "menu" not in st.session_state:
    st.session_state.menu = load_menu()
if "cart" not in st.session_state:
    st.session_state.cart = []
if "selected_drink" not in st.session_state:
    st.session_state.selected_drink = None
if "last_bill" not in st.session_state:
    st.session_state.last_bill = None
if "bill_counter" not in st.session_state:
    st.session_state.bill_counter = 0

menu = st.session_state.menu


def pick_drink(name: str):
    st.session_state.selected_drink = name


def remove_item(idx: int):
    if 0 <= idx < len(st.session_state.cart):
        st.session_state.cart.pop(idx)


def clear_cart():
    st.session_state.cart = []


def new_order():
    st.session_state.cart = []
    st.session_state.last_bill = None


# ----------------------------------------------------------------------------
# SIDEBAR: THÔNG TIN QUÁN + QUẢN LÝ MENU
# ----------------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ Cài đặt")
    shop = st.text_input("Tên quán", "TRÀ SỮA HẠNH PHÚC")
    address = st.text_input("Địa chỉ", "123 Nguyễn Huệ, Q.1, TP.HCM")
    phone = st.text_input("Điện thoại", "0900 000 000")
    cashier = st.text_input("Thu ngân", "Nhân viên 01")
    discount_pct = st.number_input("Giảm giá (%)", 0, 100, 0, step=5)
    vat_pct = st.selectbox("VAT (%)", [0, 8, 10], index=0)

    st.divider()
    with st.expander("🍹 Quản lý menu & link ảnh"):
        st.caption(
            "Dán **link ảnh** vào cột *Link ảnh*. Cách lấy trên Google Hình ảnh: "
            "bấm vào ảnh → chuột phải → **Sao chép địa chỉ hình ảnh** "
            "(link nên kết thúc bằng .jpg / .png / .webp)."
        )
        drinks_df = pd.DataFrame(menu["drinks"], columns=["name", "price", "image"])
        edited_drinks = st.data_editor(
            drinks_df,
            num_rows="dynamic",
            use_container_width=True,
            key="drinks_editor",
            column_config={
                "name": st.column_config.TextColumn("Tên nước", required=True),
                "price": st.column_config.NumberColumn("Giá size S (đ)", min_value=0, step=1000, format="%d"),
                "image": st.column_config.TextColumn("Link ảnh"),
            },
        )
        st.markdown("**Topping**")
        tops_df = pd.DataFrame(menu["toppings"], columns=["name", "price"])
        edited_tops = st.data_editor(
            tops_df,
            num_rows="dynamic",
            use_container_width=True,
            key="toppings_editor",
            column_config={
                "name": st.column_config.TextColumn("Tên topping", required=True),
                "price": st.column_config.NumberColumn("Giá (đ)", min_value=0, step=1000, format="%d"),
            },
        )
        if st.button("💾 Lưu menu", use_container_width=True):
            new_menu = {
                "drinks": df_to_records(edited_drinks, with_image=True),
                "toppings": df_to_records(edited_tops, with_image=False),
            }
            if not new_menu["drinks"]:
                st.error("Menu phải có ít nhất 1 loại nước.")
            else:
                st.session_state.menu = new_menu
                try:
                    save_menu(new_menu)
                    st.success("Đã lưu menu!")
                except Exception as ex:
                    st.warning(f"Đã cập nhật tạm thời nhưng không ghi được file: {ex}")
                st.rerun()

    with st.expander("📷 Tải ảnh món từ máy"):
        st.caption("Chọn món, tải ảnh .jpg/.png/.webp lên. Ảnh được lưu trong thư mục `images/` cạnh `app.py`.")
        up_drink = st.selectbox("Món", [d["name"] for d in menu["drinks"]], key="up_drink")
        up_file = st.file_uploader("Ảnh", type=["jpg", "jpeg", "png", "webp"], key="up_file")
        if st.button("Lưu ảnh cho món này", use_container_width=True, disabled=up_file is None):
            try:
                IMG_DIR.mkdir(exist_ok=True)
                ext = Path(up_file.name).suffix.lower() or ".jpg"
                rel = f"images/{slugify(up_drink)}{ext}"
                (IMG_DIR / f"{slugify(up_drink)}{ext}").write_bytes(up_file.getvalue())
                for d in st.session_state.menu["drinks"]:
                    if d["name"] == up_drink:
                        d["image"] = rel
                save_menu(st.session_state.menu)
                st.success(f"Đã lưu ảnh cho {up_drink}")
                st.rerun()
            except Exception as ex:
                st.error(f"Không lưu được ảnh: {ex}")

# ----------------------------------------------------------------------------
# GIAO DIỆN CHÍNH
# ----------------------------------------------------------------------------
st.title("🧋 " + (shop or "Quán Trà Sữa"))
st.caption("Chọn nước → chọn size, topping, đường, đá → thêm vào đơn → chốt hóa đơn.")

drinks = menu["drinks"]
drink_map = {d["name"]: d for d in drinks}
topping_map = {t["name"]: t["price"] for t in menu["toppings"]}

if st.session_state.selected_drink not in drink_map:
    st.session_state.selected_drink = drinks[0]["name"]

left, right = st.columns([3, 2], gap="large")

# ===================== CỘT TRÁI: MENU + TÙY CHỌN =====================
with left:
    st.subheader("📋 Menu")
    cols_per_row = 4
    for start in range(0, len(drinks), cols_per_row):
        cols = st.columns(cols_per_row)
        for col, d in zip(cols, drinks[start:start + cols_per_row]):
            with col:
                with st.container(border=True):
                    st.markdown(img_html(d["image"], 110, d["name"]), unsafe_allow_html=True)
                    st.markdown(f"**{d['name']}**")
                    st.caption(f"Từ {vnd(d['price'])}")
                    is_sel = d["name"] == st.session_state.selected_drink
                    st.button(
                        "✅ Đang chọn" if is_sel else "Chọn",
                        key=f"pick_{start}_{d['name']}",
                        on_click=pick_drink,
                        args=(d["name"],),
                        type="primary" if is_sel else "secondary",
                        use_container_width=True,
                    )

    st.divider()
    sel = drink_map[st.session_state.selected_drink]
    st.subheader(f"🧾 Tùy chọn: {sel['name']}")

    c_img, c_opt = st.columns([1, 2])
    with c_img:
        st.markdown(img_html(sel["image"], 220, sel["name"]), unsafe_allow_html=True)
    with c_opt:
        size = st.radio("Size", list(SIZES.keys()), horizontal=True,
                        format_func=lambda s: f"{s} (+{vnd(SIZES[s])})" if SIZES[s] else f"{s}")
        toppings = st.multiselect("Topping", list(topping_map.keys()),
                                  format_func=lambda t: f"{t} (+{vnd(topping_map[t])})")
        c1, c2 = st.columns(2)
        sugar = c1.select_slider("Phần đường", SUGAR_OPTIONS, value="70%")
        ice = c2.selectbox("Đá", ICE_OPTIONS, index=2)
        c3, c4 = st.columns([1, 2])
        qty = c3.number_input("Số lượng", 1, 99, 1)
        note = c4.text_input("Ghi chú", placeholder="VD: ít ngọt, mang đi...")

    unit_price = sel["price"] + SIZES[size] + sum(topping_map[t] for t in toppings)
    st.info(f"Đơn giá: **{vnd(unit_price)}**  ×  {qty}  =  **{vnd(unit_price * qty)}**")

    if st.button("➕ Thêm vào đơn", type="primary", use_container_width=True):
        st.session_state.cart.append({
            "name": sel["name"], "size": size, "toppings": list(toppings),
            "sugar": sugar, "ice": ice, "qty": int(qty), "note": note.strip(),
            "unit_price": int(unit_price),
        })
        st.session_state.last_bill = None
        st.toast(f"Đã thêm {qty} × {sel['name']}", icon="🧋")
        st.rerun()

# ===================== CỘT PHẢI: GIỎ HÀNG + THANH TOÁN =====================
with right:
    st.subheader("🛒 Đơn hàng")
    cart = st.session_state.cart

    if not cart:
        st.write("_Chưa có món nào._")
    for i, it in enumerate(cart):
        with st.container(border=True):
            c_a, c_b = st.columns([4, 1])
            with c_a:
                st.markdown(f"**{it['qty']} × {it['name']}** ({it['size']})")
                detail = f"Đường {it['sugar']} · Đá {it['ice']}"
                if it["toppings"]:
                    detail += " · + " + ", ".join(it["toppings"])
                if it["note"]:
                    detail += f" · 📝 {it['note']}"
                st.caption(detail)
                st.markdown(f"**{vnd(it['unit_price'] * it['qty'])}**")
            with c_b:
                st.button("🗑️", key=f"del_{i}", on_click=remove_item, args=(i,), help="Xóa món")

    subtotal = sum(it["unit_price"] * it["qty"] for it in cart)
    discount = round(subtotal * discount_pct / 100)
    after_discount = subtotal - discount
    vat = round(after_discount * vat_pct / 100)
    total = after_discount + vat

    st.divider()
    st.write(f"Tạm tính: **{vnd(subtotal)}**")
    if discount:
        st.write(f"Giảm giá ({discount_pct}%): **-{vnd(discount)}**")
    if vat:
        st.write(f"VAT ({vat_pct}%): **{vnd(vat)}**")
    st.metric("💰 TỔNG TIỀN BILL", vnd(total))

    customer = st.text_input("Tên khách (không bắt buộc)")
    paid = st.number_input("Khách đưa (đ)", min_value=0, step=1000, value=0)
    change = 0
    if paid:
        if paid >= total:
            change = paid - total
            st.success(f"Tiền thối: {vnd(change)}")
        else:
            st.warning(f"Còn thiếu: {vnd(total - paid)}")

    b1, b2 = st.columns(2)
    if b1.button("🧾 Chốt & tạo hóa đơn", type="primary", use_container_width=True, disabled=not cart):
        if paid and paid < total:
            st.error("Khách đưa chưa đủ tiền!")
        else:
            st.session_state.bill_counter += 1
            t = now_str()
            st.session_state.last_bill = {
                "no": f"HD{t:%y%m%d}-{st.session_state.bill_counter:03d}",
                "time": f"{t:%d/%m/%Y %H:%M:%S}",
                "shop": shop, "address": address, "phone": phone, "cashier": cashier,
                "customer": customer.strip(),
                "items": [dict(x) for x in cart],
                "subtotal": subtotal, "discount_pct": discount_pct, "discount": discount,
                "vat_pct": vat_pct, "vat": vat, "total": total,
                "paid": int(paid), "change": int(change),
            }
            st.rerun()
    b2.button("🧹 Xóa đơn", use_container_width=True, on_click=clear_cart, disabled=not cart)

# ----------------------------------------------------------------------------
# HÓA ĐƠN: XEM, TẢI, IN
# ----------------------------------------------------------------------------
bill = st.session_state.last_bill
if bill:
    st.divider()
    st.subheader(f"🖨️ Hóa đơn {bill['no']}")
    st.caption("Bấm **In hóa đơn** trong khung bên dưới để chọn máy in (khổ giấy 80mm), "
               "hoặc tải file HTML/TXT về rồi in từ máy tính kết nối máy in.")

    d1, d2, d3 = st.columns([1, 1, 1])
    d1.download_button("⬇️ Tải hóa đơn (HTML)", data=build_bill_html(bill).encode("utf-8"),
                       file_name=f"{bill['no']}.html", mime="text/html", use_container_width=True)
    d2.download_button("⬇️ Tải hóa đơn (TXT)", data=build_bill_text(bill).encode("utf-8"),
                       file_name=f"{bill['no']}.txt", mime="text/plain", use_container_width=True)
    d3.button("🆕 Đơn mới", on_click=new_order, use_container_width=True)

    components.html(build_bill_html(bill, with_print_button=True), height=620, scrolling=True)
