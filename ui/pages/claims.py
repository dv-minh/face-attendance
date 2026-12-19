"""Admin: duyệt khiếu nại, so mặt trong ảnh với ảnh mẫu, dùng làm ảnh mẫu (FR-15)."""

from collections.abc import Callable

import streamlit as st
from sqlalchemy.orm import Session

from core import config
from core.services import ServiceError, claims
from ui.components import db_session, select_class, stored_image

IMAGE_WIDTH = 120


def _flash(message: str) -> None:
    st.session_state["flash"] = message


def _run(action: Callable[[Session], None], message: str) -> None:
    """Gọi service; bấm lại sau khi đã duyệt sẽ báo "không còn chờ duyệt" thay vì ghi trùng."""
    try:
        with db_session() as db:
            action(db)
    except ServiceError as error:
        st.error(str(error))
        return
    _flash(message)
    st.rerun()


def _images(claim: claims.ClaimView) -> None:
    """Mặt trong ảnh cạnh các ô ảnh mẫu; một st.image nhiều ảnh tự xuống dòng trên điện thoại."""
    images: list[bytes] = []
    captions: list[str] = []
    if claim.crop_key:
        images.append(stored_image(claim.crop_key))
        captions.append(f"Mặt số {claim.face_no}")
    for slot in claim.slots:
        if slot.image_key:
            images.append(stored_image(slot.image_key))
            captions.append(f"Ảnh mẫu ô {slot.slot}")
    if images:
        st.image(images, caption=captions, width=IMAGE_WIDTH)
    empty = [str(slot.slot) for slot in claim.slots if not slot.image_key]
    notes = ([] if claim.crop_key else ["Không gắn mặt"]) + (
        [f"Ô chưa có ảnh mẫu: {', '.join(empty)}"] if empty else []
    )
    if notes:
        st.caption(" · ".join(notes))


def _claim_card(claim: claims.ClaimView) -> None:
    with st.container(border=True):
        st.markdown(
            f"**{claim.student_label}** · buổi {claim.session_date:%d/%m/%Y} · "
            f"gửi lúc {claim.created_at:%H:%M %d/%m/%Y}"
        )
        _images(claim)
        if claim.note:
            st.markdown(f"Ghi chú: _{claim.note}_")
        if claim.similarities:
            st.write(
                "Độ giống với ảnh mẫu: "
                + " · ".join(f"ô {s.slot}: {s.similarity:.2f}" for s in claim.similarities)
            )
        elif claim.crop_key:
            st.caption("Sinh viên chưa có ảnh mẫu nào để so.")
        if claim.low_similarity:
            st.warning(
                f"Mặt này không giống ảnh mẫu nào (dưới {config.TEMPLATE_SIMILARITY_WARN:.2f}). "
                "Kiểm tra có đúng người không trước khi duyệt."
            )
        if claim.other_claims:
            st.info(
                f"Còn {claim.other_claims} khiếu nại khác vào cùng mặt này; "
                "duyệt khiếu nại này thì các khiếu nại kia tự bị từ chối."
            )

        key = f"claim_{claim.claim_id}"
        approve_column, reject_column = st.columns(2)
        with approve_column:
            if st.button("Duyệt", type="primary", key=f"{key}_approve", width="stretch"):
                _run(
                    lambda db: claims.approve_claim(db, claim.claim_id),
                    f"Đã duyệt khiếu nại của {claim.student_label}.",
                )
        with reject_column.popover("Từ chối", width="stretch"):
            reason = st.text_input("Lý do (sinh viên sẽ thấy)", key=f"{key}_reason")
            if st.button("Xác nhận từ chối", key=f"{key}_reject"):
                _run(
                    lambda db: claims.reject_claim(db, claim.claim_id, reason),
                    f"Đã từ chối khiếu nại của {claim.student_label}.",
                )
        if claim.crop_key:
            with st.popover("Duyệt và dùng làm ảnh mẫu, thay ô số…", width="stretch"):
                filled = {slot.slot for slot in claim.slots if slot.image_key}
                options = [slot.slot for slot in claim.slots]
                empty = [n for n in options if n not in filled]
                slot = st.radio(
                    "Thay ô số",
                    options=options,
                    index=options.index(empty[0]) if empty else 0,
                    format_func=lambda n: f"Ô {n} · {'đã có, sẽ thay' if n in filled else 'trống'}",
                    key=f"{key}_slot",
                )
                if st.button("Duyệt, thay ô", type="primary", key=f"{key}_template"):
                    _run(
                        lambda db: claims.approve_claim(db, claim.claim_id, slot),
                        f"Đã duyệt khiếu nại và thay ô {slot} của {claim.student_label}.",
                    )


def claims_page() -> None:
    st.title("Khiếu nại")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    with st.columns([2, 1])[0], db_session() as db:
        class_ = select_class(db)
    if class_ is None:
        return
    with db_session() as db:
        pending = claims.list_pending_claims(db, class_.id)
    if not pending:
        st.info("Không có khiếu nại nào đang chờ duyệt.")
        return
    st.caption(
        f"Có {len(pending)} khiếu nại đang chờ. Duyệt thì sinh viên được tính có mặt ở buổi đó; "
        "trạng thái này không bị ghi đè khi thêm hoặc xóa ảnh."
    )
    with st.columns([2, 1])[0]:
        for claim in pending:
            _claim_card(claim)


claims_page()
