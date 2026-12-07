# شرح المناقشة — Person 4

أنا مسؤولة عن Cleaning Lead. باخد الداتا الخام المحفوظة من M1 وملف historical hints من M3، وأنضفهم من غير ما أعدل الـ Raw Data.

- `src/clean.py` / `load_nobel_auditable`: بقرأ صفحات JSON بعد ما أتأكد من SHA-256. ليه مش load_nobel بس؟ لأنها بتشيل الـ duplicate IDs قبل ما أسجلها في الـ changelog.
- `classify`: لو orgName موجود من غير حقول شخصية بتبقى مؤسسة. لو gender ناقص لوحده مش معناه مؤسسة. حفظت 28 مؤسسة و31 جائزة في organizations.csv.
- `deduplicate`: الـ ID مفتاح الشخص، ومفتاح الجائزة هو ID + award year + category. Marie Curie عندها جائزتين حقيقيتين؛ مينفعش أمسح واحدة. لو فيه نفس المفتاح مرتين بس البيانات مختلفة بسجل التعارض وأحفظ الأصل. الداتا الحالية فيها صفر تكرارات، واختبرت حالات مصطنعة في tests/test_m4_clean.py.
- `src/country_mapping.py` / `CountryMapper.map`: الدولة التاريخية زي Prussia ممكن تكون مرتبطة بألمانيا أو بولندا؛ باستخدم countryNow وسياق الميلاد لكل شخص. مش بعمل تحويل ثابت لكل الإمبراطوريات. بطابق مع أكواد World Bank من خلال exact أو alias. عندي 598 exact و397 alias، و5 حالات unresolved. الـ 48 flags من M3 محفوظة للمراجعة.
- Fuzzy matching: SequenceMatcher بيقيس تشابه النص بعد normalization. اخترت 0.90 كبداية محافظة، مش احتمال إحصائي. أي fuzzy candidate محتاج مراجعة بشرية قبل ما نستخدم الكود. مفيش fuzzy match مطلوب في البيانات الفعلية بعد الـ aliases؛ الاختبارات بتثبت إن الكود بيشتغل في الحالات دي. أقدر أغير cleaning.fuzzy_threshold في config.yaml.
- `clean_population`: استخدمت Region metadata عشان أشيل الـ aggregates، مش عشان اسم الدولة شكله غريب. الـ INX اسمه Not classified ومش اقتصاد، فاستبعدته. الناتج 217 من 266، وحفظت الـ49 مع سبب الاستبعاد.
- Missing values: مش بملأ gender أو population بقيم مخترعة؛ population الناقص مش صفر، وdeath date الناقص مش بالضرورة خطأ. التاريخ اللي ناقص شهر أو يوم بسيبه لـ M5. عندي 30 خلية population ناقصة في الداتا المحتفظ بها.
- `src/changelog.py` / `ChangeLog.add`: بسجل step, column, rule, rows_affected, before/after example. عندي ملف record-level فيه ID واسم الملف والصف. لو الدكتور عايز يتتبع صف أفتح الـ JSON الأصلي وأروح لـ source_row وsource_prize_index (الاتنين بيبدأوا من 1).
- Row reconciliation: 1028 = 1000 + 28، 1036 = 1005 + 31، 266 = 217 + 49. كل مستوى لوحده عشان مينفعش أقارن عدد الأشخاص بعدد الجوائز.
- Figure 5: الرسم المؤقت فيه 959 عمر صالح قبل وبعد، واستبعد من الرسم فقط 46 صف فيهم سنة awardYear مختلفة عن سنة dateAwarded. لازم M5 يحدد السياسة النهائية. مش بقول إن الرسم نهائي قبل كده.
- ليه Wikipedia counts مختلفة؟ ممكن الشخص يتحسب في أكتر من دولة حسب الولادة والجنسية والانتماء، لكن إحنا بنستخدم مكان الميلاد الحالي ومفتاح واضح لكل شخص أو جائزة؛ M2 هيعمل المقارنة الكمية النهائية.
- Offline: من root شغل python src/clean.py. الاختبار بيمنع requests وsocket.connect، ويقارن نتايج تشغيلين وهاش الملفات الخام. 84 اختبار نجحوا، منهم 16 M4.

## Screenshots حقيقية للتسليم
شغل python src/clean.py وصور الـ summary، وبعدها PYTHONPATH=src python -m pytest tests -q (في PowerShell عيّن المتغير زي README_M4). صور ملفات country_mapping.csv وm4_country_review.csv وcleaning_changelog.csv وm4_row_counts.csv وFigure 5 المؤقت. متقدمش صورة أو claim إن M5 خلص وهو لسه مش موجود.
