"""m55: Đánh giá, xếp loại chất lượng viên chức — dùng NỘI BỘ Viện.

BỐI CẢNH
Trường ĐH Nông Lâm có hệ thống đánh giá riêng (Hiệu trưởng xếp loại cuối). Tính năng
này là phần CỦA VIỆN, làm trước khi đưa lên Trường: viên chức tự chấm theo bộ tiêu chí
của Trường + gắn minh chứng, Hội đồng của Viện chấm và đề xuất xếp loại, lãnh đạo Viện
chốt, rồi xuất bảng tổng hợp để nhập lên hệ thống Trường. Giao diện bám theo hệ thống
Trường (phiếu chấm hai cột "Cá nhân tự chấm" / "Hội đồng", phiếu ĐGPL theo NĐ 90/2020).

QUY TẮC TÍNH — xem docstring app/services/staff_eval_scoring.py.

BẢNG
- eval_templates / _groups / _criteria / _levels: bộ tiêu chí ("mẫu" của Trường, vd Mẫu
  số 5.2 cho KTV, NCV, KS). Mỗi tiêu chí có các MỨC loại trừ nhau, mỗi mức một số điểm
  cố định — người chấm chọn mức, không gõ điểm. Mẫu đã có phiếu dùng thì không sửa (đổi
  bộ tiêu chí = nạp mẫu mới), nên không cần chụp bản sao vào từng phiếu.
- eval_periods: kỳ đánh giá theo năm; eval_period_council: thành viên Hội đồng của kỳ.
- eval_forms: phiếu của một người trong một kỳ (duy nhất theo kỳ + người).
- eval_form_items: mức tự chấm / Hội đồng chấm cho từng tiêu chí. Minh chứng gắn vào
  attachments với owner_type 'eval_item' (owner_id = id dòng này).
- eval_bonus_items: các khoản điểm cộng (tự kê + Hội đồng duyệt), có trần theo mẫu.

Bộ tiêu chí "NLU-Mẫu số 5.2-KTV,NCV,KS" được nạp sẵn, chép từ hệ thống của Trường
(ảnh chụp tháng 12/2026). Phần hướng dẫn (i) của từng mức và nội dung điểm cộng chưa có
— bổ sung khi có file Excel gốc.
"""
import json

from alembic import op
from sqlalchemy import text

revision: str = "1718870400054"
down_revision: str = "1718870400053"
branch_labels = None
depends_on = None

_OWNER_TYPES_PREV = (
    "test_request", "sample", "sample_result", "chemical", "chem_lot",
    "document", "document_version", "equipment", "calibration", "hr_profile",
    "publication", "form_template", "form_submission", "sample_intake",
    "sample_dispatch", "research_project", "research_contract", "teaching_course",
    "staff_activity", "training_certificate", "test_report",
)


def _owner_check(types) -> str:
    return ", ".join(f"'{t}'" for t in types)


# (mã nhóm, tên nhóm, điểm tối đa, [(mã tiêu chí, tên, điểm tối đa, [(mức, điểm), ...])])
TEMPLATE_5_2 = [
    ("1", "Ý thức tổ chức kỷ luật; phẩm chất chính trị, đạo đức, lối sống", 15, [
        ("1.1", "Chấp hành chủ trương, đường lối của Đảng, chính sách pháp luật của Nhà nước "
                "và nội quy, quy chế của Trường", 5, [
            ("Chấp hành nghiêm, gương mẫu, được nêu gương điển hình", 5),
            ("Chấp hành tốt, không có phản ánh, nhắc nhở", 4),
            ("Vi phạm quy chế bị nhắc nhở hoặc có biên bản, kết luận vi phạm", 2),
        ]),
        ("1.2", "Phẩm chất chính trị, đạo đức nghề nghiệp, liêm chính và tác phong văn hóa "
                "công sở", 5, [
            ("Chuẩn mực, được nêu gương về đạo đức nghề nghiệp", 5),
            ("Đạt chuẩn đạo đức nghề nghiệp", 4),
            ("Cần lưu ý tác phong ứng xử, Vi phạm đạo đức nghề nghiệp", 2),
        ]),
        ("1.3", "Tinh thần đoàn kết nội bộ, trách nhiệm tập thể và ý thức tiết kiệm, bảo vệ "
                "tài sản công", 5, [
            ("Đoàn kết cao, giữ gìn tài sản", 5),
            ("Đoàn kết tốt, thực hành tiết kiệm", 4),
            ("Mất đoàn kết/làm hỏng tài sản công", 2),
        ]),
    ]),
    ("2", "Kết quả thực hiện chức trách, nhiệm vụ được giao", 65, [
        ("2.1", "Hoàn thành định mức giảng dạy thực hành, hướng dẫn thí nghiệm/rèn nghề", 16, [
            ("Đạt 100% ĐM giảng dạy thực hành, hướng dẫn thí nghiệm", 16),
            ("Đạt 85-99% định mức", 14),
            ("Đạt 70-84% định mức", 13),
            ("Dưới 70% định mức/ bỏ lớp giảng dạy", 10),
        ]),
        ("2.2", "Hoàn thành định mức nghiên cứu khoa học (đề tài/dự án KH&CN, thực nghiệm, "
                "bài báo, chuyển giao KT)", 15, [
            ("Vượt >=125% ĐM NCKH / công bố QT", 15),
            ("Vượt 110-124% ĐM NCKH", 13.5),
            ("Đạt 100-109% ĐM NCKH", 12),
            ("Đạt 75-99% ĐM NCKH", 9),
            ("Dưới 75% ĐM NCKH", 5),
            ("Không thực hiện NCKH - 0% ĐM", 0),
        ]),
        ("2.3", "Quản lý, vận hành phòng thí nghiệm, trại thực nghiệm, xưởng và chuẩn hóa quy "
                "trình phân tích mẫu, bảo đảm an toàn", 10, [
            ("Vận hành đạt 100% kế hoạch, an toàn tuyệt đối và chuẩn hóa từ 01 quy trình hoặc "
             "giải pháp tối ưu trở lên", 10),
            ("Vận hành đạt 100% kế hoạch, bảo đảm đầy đủ vật tư, thiết bị và tuyệt đối an toàn", 8),
            ("Có từ 01 đến 02 lần chậm hoặc thiếu sót nhẹ trong chuẩn bị vật tư, vận hành nhưng "
             "chưa gây gián đoạn", 6),
            ("Thiếu sót từ 03 lần trở lên, làm gián đoạn thực hành hoặc vi phạm quy định an toàn", 2),
        ]),
        ("2.4", "Thực hiện các nhiệm vụ khác được phân công và tham gia tập huấn chuyên môn, an "
                "toàn lao động theo triệu tập", 4, [
            ("Hoàn thành đầy đủ nhiệm vụ được giao và hoàn thành xuất sắc nhiệm vụ đột xuất hoặc "
             "có chứng chỉ kỹ thuật, chuyên môn mới", 4),
            ("Hoàn thành đầy đủ 100% các nhiệm vụ khác được phân công và lớp tập huấn khi có "
             "triệu tập", 3),
            ("Còn từ 01 đến 02 lần chậm tiến độ nhiệm vụ được giao hoặc vắng 01 buổi tập huấn "
             "không lý do", 2),
            ("Từ chối không lý do, không hoàn thành nhiệm vụ được giao hoặc bỏ tập huấn", 0.5),
        ]),
        ("2.5", "Tham gia tích cực các hoạt động chung do Khoa, Viện, Trung tâm và Nhà trường "
                "tổ chức", 3, [
            ("Tham gia đầy đủ 100% và làm nòng cốt tổ chức từ 01 hoạt động chung của đơn vị, "
             "Trường trở lên", 3),
            ("Tham gia đầy đủ 100% các hoạt động chung của đơn vị, Nhà trường theo triệu tập", 2.5),
            ("Có từ 01 đến 02 lần vắng mặt không có lý do chính đáng trong các hoạt động chung", 1.5),
            ("Vắng mặt không có lý do chính đáng từ 03 lần trở lên trong các hoạt động chung", 0.5),
        ]),
        ("2.6", "Thực hiện đạo đức nghề nghiệp, liêm chính khoa học và tiết kiệm hóa chất, vật "
                "tư, thiết bị, tài sản công", 5, [
            ("Gương mẫu đạo đức, liêm chính khoa học và có giải pháp tiết kiệm hóa chất, vật tư, "
             "thiết bị hiệu quả", 5),
            ("Thực hiện tốt đạo đức nghề nghiệp, liêm chính khoa học, sử dụng tiết kiệm và bảo "
             "quản tốt tài sản, thiết bị", 4),
            ("Không vi phạm đạo đức, liêm chính khoa học nhưng có sơ suất nhỏ làm hao hụt vật tư "
             "hoặc bảo quản thiết bị", 3),
            ("Vi phạm đạo đức nghề nghiệp, liêm chính khoa học hoặc gây thất thoát, hư hỏng, "
             "lãng phí tài sản, thiết bị", 1),
        ]),
        ("2.7", "Chấp hành giờ giấc giảng dạy thực hành, tiến độ nghiên cứu khoa học, lịch trực "
                "Phòng thí nghiệm và nội quy ATVSLĐ & PCCC", 3, [
            ("Gương mẫu, chấp hành tuyệt đối giờ giấc, ca trực, an toàn", 3),
            ("Đúng giờ, đủ ca trực, an toàn", 2.5),
            ("Trễ/sơ suất 1-2 lần", 1.5),
            ("Bỏ ca trực / vi phạm nội quy", 0.5),
        ]),
        ("2.8", "Thái độ lịch sự, tận tình hỗ trợ giảng viên, sinh viên thực hành, đồng nghiệp "
                "nghiên cứu khoa học và đối tác", 3, [
            ("Thái độ tận tình, hỗ trợ hiệu quả, không có phản ánh và có ghi nhận biểu dương, "
             "khen ngợi", 3),
            ("Thái độ lịch sự, nhã nhặn, hỗ trợ kịp thời và không có góp ý, phản ánh tiêu cực", 2.5),
            ("Có từ 01 đến 02 lần phản hồi, hỗ trợ chậm hoặc góp ý nhẹ về thái độ giao tiếp", 1.5),
            ("Có từ 01 phản ánh chính thức về thái độ thiếu chuẩn mực hoặc thiếu tinh thần hợp tác",
             0.5),
        ]),
        ("2.9", "Tham gia phục vụ cộng đồng, chuyển giao kỹ thuật, công tác Đảng, đoàn thể", 6, [
            ("Chủ trì chuyển giao kỹ thuật/phục vụ cộng đồng", 6),
            ("Tham gia tích cực trong chuyển giao kỹ thuật/tập huấn doanh nghiệp, phục vụ cộng đồng",
             4.5),
            ("Tham gia mức cơ bản", 3),
            ("Ít tham gia hoạt động cộng đồng", 1),
        ]),
    ]),
    ("3", "Năng lực cá nhân", 20, [
        ("3.1", "Trình độ chuyên môn", 3, [
            ("Có trình độ Tiến sĩ", 3),
            ("Có trình độ Thạc sĩ", 2.5),
            ("Có trình độ Đại học", 1.5),
        ]),
        ("3.2", "Năng lực quản lý, lưu trữ hồ sơ kỹ thuật, nhật ký thực nghiệm, dữ liệu nghiên "
                "cứu và minh chứng kiểm định, nghiệm thu", 4, [
            ("Quản lý, lưu trữ đầy đủ 100% hồ sơ kỹ thuật, nhật ký thực nghiệm, dữ liệu khoa học, "
             "không có thiếu sót và truy xuất kịp thời", 4),
            ("Lưu trữ đầy đủ hồ sơ kỹ thuật, nhật ký, dữ liệu theo quy định, có 01 thiếu sót nhỏ "
             "đã bổ sung kịp thời", 3),
            ("Thiếu hoặc chậm cập nhật từ 02 đến 03 đầu mục hồ sơ kỹ thuật, nhật ký, dữ liệu khi "
             "kiểm tra, rà soát", 1.5),
            ("Thiếu từ 04 đầu mục trở lên, để thất lạc hồ sơ kỹ thuật, dữ liệu gốc hoặc sai lệch "
             "nghiêm trọng", 0),
        ]),
        ("3.3", "Mức độ xây dựng, cập nhật tài liệu hướng dẫn thực hành, đề cương nghiên cứu "
                "hoặc tài liệu chuyên môn, kỹ thuật", 3, [
            ("Cập nhật đầy đủ 100% tài liệu chuyên môn, hướng dẫn thực hành hoặc đề cương nghiên "
             "cứu và biên soạn mới, cải tiến từ 01 nội dung trở lên", 3),
            ("Xây dựng, cập nhật đầy đủ 100% tài liệu hướng dẫn thực hành, đề cương nghiên cứu "
             "hoặc tài liệu kỹ thuật đúng hạn", 2.25),
            ("Hoàn thiện từ 80% đến dưới 100% tài liệu hướng dẫn thực hành, đề cương nghiên cứu "
             "hoặc tài liệu kỹ thuật", 1.5),
            ("Hoàn thiện dưới 80% hoặc thiếu tài liệu hướng dẫn thực hành, đề cương nghiên cứu, "
             "tài liệu kỹ thuật theo yêu cầu", 0.5),
        ]),
        ("3.4", "Tinh thần chủ động xử lý sự cố kỹ thuật phát sinh và thực hiện công việc đột "
                "xuất của đơn vị", 2, [
            ("Chủ động xử lý hiệu quả từ 02 sự cố kỹ thuật phát sinh hoặc nhiệm vụ đột xuất trở "
             "lên", 2),
            ("Chủ động xử lý hiệu quả 01 sự cố kỹ thuật phát sinh hoặc hoàn thành tốt 01 nhiệm vụ "
             "đột xuất", 1.6),
            ("Chỉ thực hiện các nhiệm vụ thường xuyên, định kỳ theo phân công", 1),
            ("Từ chối không lý do, không hoàn thành nhiệm vụ đột xuất hoặc để tình trạng hỏng hóc, "
             "sự cố kéo dài", 0),
        ]),
        ("3.5", "Năng lực khai thác phần mềm chuyên ngành, xử lý dữ liệu số và sử dụng các hệ "
                "thống số của Nhà trường", 1.5, [
            ("Thành thạo 100% hệ thống số của Trường và khai thác hiệu quả từ 02 phần mềm chuyên "
             "ngành trở lên (hoặc hướng dẫn đồng nghiệp)", 1.5),
            ("Sử dụng đầy đủ 100% hệ thống số của Trường và thành thạo 01 phần mềm chuyên ngành "
             "theo vị trí", 1.2),
            ("Sử dụng tin học cơ bản và hệ thống số nhưng còn 01 đến 02 lần cần hỗ trợ thao tác", 0.8),
            ("Từ 03 lần trở lên phải nhờ xử lý hộ trên hệ thống số hoặc chưa sử dụng được phần mềm "
             "chuyên ngành", 0.3),
        ]),
        ("3.6", "Sáng kiến cải tiến kỹ thuật, tối ưu vận hành thiết bị, hệ thống và ứng dụng "
                "công cụ số, trí tuệ nhân tạo", 1.5, [
            ("Đề xuất, triển khai từ 01 giải pháp cải tiến kỹ thuật, tối ưu thiết bị hoặc ứng "
             "dụng số áp dụng chung tại đơn vị và hướng dẫn đồng nghiệp", 1.5),
            ("Có từ 01 giải pháp cải tiến kỹ thuật, phương pháp thực hành hoặc ứng dụng phần mềm, "
             "công cụ số mới có minh chứng", 1.2),
            ("Thực hiện đúng quy trình kỹ thuật sẵn có và sử dụng công cụ số ở mức cơ bản", 0.8),
            ("Chưa có hoạt động cải tiến kỹ thuật và chưa ứng dụng công cụ số hỗ trợ công việc", 0.4),
        ]),
        ("3.7", "Năng lực phối hợp, hợp tác công tác với giảng viên, nhóm nghiên cứu và các đơn "
                "vị trong, ngoài Trường", 2, [
            ("Phối hợp đúng hạn 100%, phản hồi yêu cầu trong vòng 48 giờ, không có phản ánh và có "
             "ghi nhận hài lòng tích cực", 2),
            ("Phối hợp đầy đủ, đúng hạn 100%, phản hồi yêu cầu trong vòng 48 giờ và không có phản "
             "ánh tiêu cực", 1.7),
            ("Có từ 01 đến 02 lần chậm phối hợp, chậm bàn giao hoặc chậm phản hồi yêu cầu quá 48 "
             "giờ", 1.3),
            ("Chậm phối hợp, chậm phản hồi từ 03 lần trở lên hoặc có từ 01 phản ánh, khiếu nại "
             "chính thức", 0.6),
        ]),
        ("3.8", "Mức độ hỗ trợ kỹ thuật, thực nghiệm cho sinh viên nghiên cứu khoa học, khóa luận "
                "tốt nghiệp và đối tác hợp tác", 1, [
            ("Trực tiếp hỗ trợ kỹ thuật, thực nghiệm từ 03 lượt sinh viên, nhóm nghiên cứu hoặc "
             "đoàn đối tác trở lên", 1),
            ("Trực tiếp hỗ trợ kỹ thuật, thực nghiệm từ 01 đến 02 lượt sinh viên, nhóm nghiên cứu "
             "hoặc đoàn đối tác", 0.85),
            ("Chưa có lượt hỗ trợ thêm cho sinh viên nghiên cứu, khóa luận hoặc đối tác (0 lượt)",
             0.6),
            ("Từ chối không lý do chính đáng hoặc gây khó khăn khi người học, đối tác đề nghị hỗ "
             "trợ chuyên môn", 0.2),
        ]),
        ("3.9", "Năng lực ngoại ngữ đáp ứng tiêu chuẩn chức danh nghề nghiệp và ứng dụng trong "
                "chuyên môn", 1, [
            ("Đạt trình độ ngoại ngữ vượt chuẩn chức danh nghề nghiệp hoặc sử dụng hiệu quả trong "
             "giảng dạy, nghiên cứu", 1),
            ("Đạt chuẩn năng lực ngoại ngữ theo tiêu chuẩn chức danh nghề nghiệp", 0.8),
            ("Chưa đạt đủ chuẩn ngoại ngữ chức danh nghề nghiệp nhưng đang học tập theo lộ trình",
             0.6),
            ("Chưa đạt chuẩn ngoại ngữ chức danh nghề nghiệp và chưa có hoạt động nâng cao trình "
             "độ", 0.2),
        ]),
        ("3.10", "Chia sẻ tri thức và cam kết đồng hành phát triển Nhà trường", 1, [
            ("Chủ trì 01 hoặc tham gia từ 02 hoạt động chia sẻ tri thức, kết nối phát triển Nhà "
             "trường trở lên", 1),
            ("Tham gia 01 hoạt động chia sẻ tri thức, kết nối hoặc lan tỏa hình ảnh Nhà trường", 0.8),
            ("Thực hiện cam kết công tác cơ bản nhưng chưa tham gia hoạt động chia sẻ tri thức, kết "
             "nối Trường", 0.55),
            ("Thoái thác hoạt động phát triển chung của Nhà trường hoặc vi phạm liêm chính học thuật",
             0.2),
        ]),
    ]),
]


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE eval_templates (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code        VARCHAR(64) NOT NULL UNIQUE,
            name        VARCHAR(255) NOT NULL,
            job_groups  VARCHAR(255),
            bonus_max   NUMERIC(6,2) NOT NULL DEFAULT 0,
            source      VARCHAR(255),
            is_active   BOOLEAN NOT NULL DEFAULT true,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_evt_bonus CHECK (bonus_max >= 0)
        );
        CREATE TABLE eval_template_groups (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            template_id UUID NOT NULL REFERENCES eval_templates(id) ON DELETE CASCADE,
            code        VARCHAR(16) NOT NULL,
            title       TEXT NOT NULL,
            max_points  NUMERIC(6,2) NOT NULL,
            sort_order  SMALLINT NOT NULL DEFAULT 0,
            CONSTRAINT uq_evg_code UNIQUE (template_id, code)
        );
        CREATE TABLE eval_template_criteria (
            id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            group_id    UUID NOT NULL REFERENCES eval_template_groups(id) ON DELETE CASCADE,
            code        VARCHAR(16) NOT NULL,
            title       TEXT NOT NULL,
            max_points  NUMERIC(6,2) NOT NULL,
            hint        TEXT,
            sort_order  SMALLINT NOT NULL DEFAULT 0
        );
        CREATE INDEX idx_evc_group ON eval_template_criteria(group_id);
        CREATE TABLE eval_template_levels (
            id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            criterion_id UUID NOT NULL REFERENCES eval_template_criteria(id) ON DELETE CASCADE,
            label        TEXT NOT NULL,
            points       NUMERIC(6,2) NOT NULL,
            hint         TEXT,
            sort_order   SMALLINT NOT NULL DEFAULT 0,
            CONSTRAINT ck_evl_points CHECK (points >= 0)
        );
        CREATE INDEX idx_evl_criterion ON eval_template_levels(criterion_id);

        CREATE TABLE eval_periods (
            id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            year                 SMALLINT NOT NULL UNIQUE,
            title                VARCHAR(255) NOT NULL,
            template_id          UUID NOT NULL REFERENCES eval_templates(id) ON DELETE RESTRICT,
            status               VARCHAR(12) NOT NULL DEFAULT 'open',
            self_deadline        DATE,
            council_deadline     DATE,
            excellent_quota_pct  SMALLINT NOT NULL DEFAULT 20,
            created_by           UUID REFERENCES users(id) ON DELETE RESTRICT,
            locked_by            UUID REFERENCES users(id) ON DELETE RESTRICT,
            locked_at            TIMESTAMPTZ,
            created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT ck_evp_status CHECK (status IN ('open','locked')),
            CONSTRAINT ck_evp_quota CHECK (excellent_quota_pct BETWEEN 0 AND 100)
        );
        CREATE TABLE eval_period_council (
            period_id  UUID NOT NULL REFERENCES eval_periods(id) ON DELETE CASCADE,
            user_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            PRIMARY KEY (period_id, user_id)
        );

        CREATE TABLE eval_forms (
            id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            period_id           UUID NOT NULL REFERENCES eval_periods(id) ON DELETE RESTRICT,
            user_id             UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            template_id         UUID NOT NULL REFERENCES eval_templates(id) ON DELETE RESTRICT,
            status              VARCHAR(12) NOT NULL DEFAULT 'draft',
            full_name           VARCHAR(255) NOT NULL,
            staff_code          VARCHAR(32),
            job_title           VARCHAR(255),
            department_name     VARCHAR(255),
            is_manager          BOOLEAN NOT NULL DEFAULT false,
            months_worked       SMALLINT NOT NULL DEFAULT 12,
            part_year_excused   BOOLEAN NOT NULL DEFAULT false,
            discipline          BOOLEAN NOT NULL DEFAULT false,
            discipline_note     TEXT,
            coefficient         NUMERIC(4,3) NOT NULL DEFAULT 1,
            coefficient_reason  TEXT,
            self_class          VARCHAR(12),
            unit_class          VARCHAR(12),
            unit_class_reason   TEXT,
            nd90                JSONB NOT NULL DEFAULT '{}'::jsonb,
            council_comment     TEXT,
            return_reason       TEXT,
            submitted_at        TIMESTAMPTZ,
            reviewed_by         UUID REFERENCES users(id) ON DELETE RESTRICT,
            reviewed_at         TIMESTAMPTZ,
            finalized_by        UUID REFERENCES users(id) ON DELETE RESTRICT,
            finalized_at        TIMESTAMPTZ,
            created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_evf_period_user UNIQUE (period_id, user_id),
            CONSTRAINT ck_evf_status
                CHECK (status IN ('draft','submitted','returned','reviewed','finalized')),
            CONSTRAINT ck_evf_months CHECK (months_worked BETWEEN 0 AND 12),
            CONSTRAINT ck_evf_coef CHECK (coefficient > 0 AND coefficient <= 1),
            CONSTRAINT ck_evf_self_class CHECK (self_class IS NULL
                OR self_class IN ('excellent','good','pass','fail')),
            CONSTRAINT ck_evf_unit_class CHECK (unit_class IS NULL
                OR unit_class IN ('excellent','good','pass','fail'))
        );
        CREATE INDEX idx_evf_period ON eval_forms(period_id);

        CREATE TABLE eval_form_items (
            id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            form_id           UUID NOT NULL REFERENCES eval_forms(id) ON DELETE CASCADE,
            criterion_id      UUID NOT NULL REFERENCES eval_template_criteria(id) ON DELETE RESTRICT,
            self_level_id     UUID REFERENCES eval_template_levels(id) ON DELETE RESTRICT,
            council_level_id  UUID REFERENCES eval_template_levels(id) ON DELETE RESTRICT,
            CONSTRAINT uq_evi_form_criterion UNIQUE (form_id, criterion_id)
        );
        CREATE TABLE eval_bonus_items (
            id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            form_id         UUID NOT NULL REFERENCES eval_forms(id) ON DELETE CASCADE,
            description     TEXT NOT NULL,
            self_points     NUMERIC(5,2) NOT NULL DEFAULT 0,
            council_points  NUMERIC(5,2),
            sort_order      SMALLINT NOT NULL DEFAULT 0,
            CONSTRAINT ck_evb_points CHECK (self_points >= 0
                AND (council_points IS NULL OR council_points >= 0))
        );
        CREATE INDEX idx_evb_form ON eval_bonus_items(form_id);
        """
    )

    # Minh chứng theo tiêu chí đi qua hạ tầng tệp dùng chung.
    op.execute("ALTER TABLE attachments DROP CONSTRAINT IF EXISTS ck_att_owner_type;")
    op.execute(
        "ALTER TABLE attachments ADD CONSTRAINT ck_att_owner_type "
        f"CHECK (owner_type IN ({_owner_check(_OWNER_TYPES_PREV + ('eval_item',))}));"
    )

    # RBAC. Ai cũng tự đánh giá được (self). Văn phòng + admin quản lý kỳ, mẫu, Hội đồng
    # (manage). Lãnh đạo + admin chốt (finalize) và luôn có quyền chấm (review); thành viên
    # Hội đồng của từng kỳ được chấm theo danh sách eval_period_council, không theo vai trò.
    op.execute(
        """
        INSERT INTO permissions (resource, action, description) VALUES
            ('staff_evaluation','self','Tự đánh giá, xếp loại chất lượng của bản thân'),
            ('staff_evaluation','review','Chấm điểm với tư cách Hội đồng đánh giá của Viện'),
            ('staff_evaluation','finalize','Chốt kết quả đánh giá, xếp loại của Viện'),
            ('staff_evaluation','manage','Quản lý kỳ đánh giá, bộ tiêu chí, Hội đồng')
        ON CONFLICT (resource, action) DO NOTHING;

        INSERT INTO roles_permissions (role, resource, action, scope) VALUES
            ('admin','staff_evaluation','self','own'),
            ('leader','staff_evaluation','self','own'),
            ('office','staff_evaluation','self','own'),
            ('qms','staff_evaluation','self','own'),
            ('reception','staff_evaluation','self','own'),
            ('lab_manager','staff_evaluation','self','own'),
            ('staff','staff_evaluation','self','own'),
            ('admin','staff_evaluation','review','all'),
            ('leader','staff_evaluation','review','all'),
            ('admin','staff_evaluation','finalize','all'),
            ('leader','staff_evaluation','finalize','all'),
            ('admin','staff_evaluation','manage','all'),
            ('office','staff_evaluation','manage','all')
        ON CONFLICT (role, resource, action) DO NOTHING;
        """
    )

    # Bộ tiêu chí Mẫu số 5.2 (KTV, NCV, KS) — chép từ hệ thống của Trường.
    conn = op.get_bind()
    tid = conn.execute(text(
        "INSERT INTO eval_templates (code, name, job_groups, bonus_max, source) "
        "VALUES (:c, :n, :j, 6, :s) RETURNING id"
    ), {
        "c": "NLU-5.2-KTV-NCV-KS",
        "n": "Mẫu số 5.2 — Kỹ thuật viên, Nghiên cứu viên, Kỹ sư",
        "j": "Kỹ thuật viên, Nghiên cứu viên, Kỹ sư",
        "s": "NLU-Mẫu số 5.2-KTV,NCV,KS.xlsx (chép từ hệ thống Trường, 12/2026)",
    }).scalar_one()
    for gi, (gcode, gtitle, gmax, criteria) in enumerate(TEMPLATE_5_2):
        gid = conn.execute(text(
            "INSERT INTO eval_template_groups (template_id, code, title, max_points, sort_order) "
            "VALUES (:t, :c, :ti, :m, :s) RETURNING id"
        ), {"t": tid, "c": gcode, "ti": gtitle, "m": gmax, "s": gi}).scalar_one()
        for ci, (ccode, ctitle, cmax, levels) in enumerate(criteria):
            cid = conn.execute(text(
                "INSERT INTO eval_template_criteria (group_id, code, title, max_points, sort_order) "
                "VALUES (:g, :c, :t, :m, :s) RETURNING id"
            ), {"g": gid, "c": ccode, "t": ctitle, "m": cmax, "s": ci}).scalar_one()
            for li, (label, pts) in enumerate(levels):
                conn.execute(text(
                    "INSERT INTO eval_template_levels (criterion_id, label, points, sort_order) "
                    "VALUES (:c, :l, :p, :s)"
                ), {"c": cid, "l": label, "p": pts, "s": li})
    # Kiểm cộng điểm ngay trong migration: mẫu chép tay mà lệch tổng thì dừng ở đây,
    # không để lọt vào phiếu của ai.
    assert sum(g[2] for g in TEMPLATE_5_2) == 100, json.dumps("tổng nhóm != 100")
    for gcode, _, gmax, criteria in TEMPLATE_5_2:
        assert abs(sum(c[2] for c in criteria) - gmax) < 1e-9, gcode
        for ccode, _, cmax, levels in criteria:
            assert abs(max(p for _, p in levels) - cmax) < 1e-9, ccode


def downgrade() -> None:
    op.execute("DELETE FROM roles_permissions WHERE resource = 'staff_evaluation';")
    op.execute("DELETE FROM permissions WHERE resource = 'staff_evaluation';")
    op.execute("DELETE FROM attachments WHERE owner_type = 'eval_item';")
    op.execute("ALTER TABLE attachments DROP CONSTRAINT IF EXISTS ck_att_owner_type;")
    op.execute(
        "ALTER TABLE attachments ADD CONSTRAINT ck_att_owner_type "
        f"CHECK (owner_type IN ({_owner_check(_OWNER_TYPES_PREV)}));"
    )
    op.execute(
        """
        DROP TABLE IF EXISTS eval_bonus_items;
        DROP TABLE IF EXISTS eval_form_items;
        DROP TABLE IF EXISTS eval_forms;
        DROP TABLE IF EXISTS eval_period_council;
        DROP TABLE IF EXISTS eval_periods;
        DROP TABLE IF EXISTS eval_template_levels;
        DROP TABLE IF EXISTS eval_template_criteria;
        DROP TABLE IF EXISTS eval_template_groups;
        DROP TABLE IF EXISTS eval_templates;
        """
    )
