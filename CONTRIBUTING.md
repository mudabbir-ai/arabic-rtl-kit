# Contributing · المساهمة

<div dir="rtl">

شكرًا لاهتمامك. المساهمات بالعربية أو الإنجليزية مقبولة.

1. اختر مهمة موسومة `good first issue` واكتب تعليقًا أنك ستعمل عليها.
2. انسخ المستودع (fork) وأنشئ فرعًا.
3. أضف اختبارًا لكل قاعدة أو إصلاح جديد في `tests/`.
4. شغّل `pytest` وتأكد أن كل الاختبارات ناجحة.
5. افتح طلب دمج (Pull Request) واشرح المشكلة والحل.

**ممنوع:** أي بيانات حقيقية لأشخاص أو مؤسسات في الأمثلة والاختبارات. استخدم نصوصًا وهمية.

</div>

## English

1. Pick a `good first issue` and comment that you're on it.
2. Fork, branch, and add a test for every new rule or fix in `tests/`.
3. Run `pytest`; all tests must pass.
4. Open a pull request describing the problem and the fix.

No real personal or organizational data in examples or tests.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest
pytest
```

Be respectful. We follow the [Contributor Covenant 2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/).
