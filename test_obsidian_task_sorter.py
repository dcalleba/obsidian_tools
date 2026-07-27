import tempfile
import unittest
from pathlib import Path

from obsidian_task_sorter import (
    create_courses_file,
    courses_copy_path,
    default_input_path,
    default_selection_path,
    default_source_path,
    selection_copy_path,
    selected_courses_text,
    sort_markdown_file,
    sort_markdown_tasks_text,
)


class SortMarkdownTasksTests(unittest.TestCase):
    def test_sorts_headings_and_task_lists(self) -> None:
        text = """# 05 Fleurs
- [ ] Fleurs
## 80 Boisson NA
- [ ] Coca
- [ ] Spa aromatisé
- [ ] Spa fruit
- [ ] Schweppes citron light
## 50 Laitage
- [ ] crème ballade
- [ ] Lait écrémé
- [ ] Lait Entier
- [ ] Beurre
- [ ] Oeufs 12
## 20 Poisson
- [ ] Crevette grise
- [ ] Saumon
- [ ] Cabillaud
- [ ] Saint-Jacques
"""

        expected = """# 05 Fleurs
- [ ] Fleurs
## 20 Poisson
- [ ] Cabillaud
- [ ] Crevette grise
- [ ] Saint-Jacques
- [ ] Saumon
## 50 Laitage
- [ ] Beurre
- [ ] crème ballade
- [ ] Lait écrémé
- [ ] Lait Entier
- [ ] Oeufs 12
## 80 Boisson NA
- [ ] Coca
- [ ] Schweppes citron light
- [ ] Spa aromatisé
- [ ] Spa fruit
"""

        self.assertEqual(sort_markdown_tasks_text(text), expected)

    def test_preserves_heading_hierarchy(self) -> None:
        text = """# 20 B
## 20 B enfant
- [ ] z
- [ ] a
# 10 A
- [ ] b
- [ ] a
"""

        expected = """# 10 A
- [ ] a
- [ ] b
# 20 B
## 20 B enfant
- [ ] a
- [ ] z
"""

        self.assertEqual(sort_markdown_tasks_text(text), expected)

    def test_write_updates_file_only_when_requested(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            note = Path(temporary_dir) / "courses.md"
            note.write_text("# 2 B\n- [ ] b\n- [ ] a\n# 1 A\n", encoding="utf-8")

            sorted_text, changed, selected_file = sort_markdown_file(note)

            self.assertTrue(changed)
            self.assertIsNone(selected_file)
            self.assertEqual(
                note.read_text(encoding="utf-8"),
                "# 2 B\n- [ ] b\n- [ ] a\n# 1 A\n",
            )
            self.assertEqual(sorted_text, "# 1 A\n# 2 B\n- [ ] a\n- [ ] b\n")

            sort_markdown_file(note, write=True)

            self.assertEqual(
                note.read_text(encoding="utf-8"),
                "# 1 A\n# 2 B\n- [ ] a\n- [ ] b\n",
            )

    def test_selection_copy_uses_fixed_name(self) -> None:
        source = Path("/tmp/courses.md")

        self.assertEqual(
            selection_copy_path(source),
            Path("/tmp/Delhaize_select.md"),
        )

    def test_courses_copy_uses_fixed_name(self) -> None:
        source = Path("/tmp/Delhaize_select.md")

        self.assertEqual(
            courses_copy_path(source),
            Path("/tmp/Delhaize_courses.md"),
        )

    def test_default_paths_use_courses_folder(self) -> None:
        self.assertEqual(
            default_source_path(),
            Path("/Users/danielcallebaut/OBSI_COCKPIT/05 Courses/Delhaize.md"),
        )
        self.assertEqual(
            default_selection_path(),
            Path(
                "/Users/danielcallebaut/OBSI_COCKPIT/05 Courses/Delhaize_select.md"
            ),
        )

    def test_default_input_uses_selection_for_courses_only(self) -> None:
        explicit = Path("/tmp/autre.md")

        self.assertEqual(
            default_input_path(explicit, courses=True, select=False),
            explicit,
        )
        self.assertEqual(
            default_input_path(None, courses=False, select=False),
            default_source_path(),
        )
        self.assertEqual(
            default_input_path(None, courses=True, select=True),
            default_source_path(),
        )
        self.assertEqual(
            default_input_path(None, courses=True, select=False),
            default_selection_path(),
        )

    def test_select_can_write_sorted_copy_without_touching_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            note = Path(temporary_dir) / "courses.md"
            note.write_text("# 2 B\n- [ ] b\n- [ ] a\n# 1 A\n", encoding="utf-8")

            sorted_text, changed, selected_file = sort_markdown_file(
                note,
                select=True,
            )

            expected = "# 1 A\n# 2 B\n- [ ] a\n- [ ] b\n"
            self.assertTrue(changed)
            self.assertEqual(sorted_text, expected)
            self.assertEqual(
                note.read_text(encoding="utf-8"),
                "# 2 B\n- [ ] b\n- [ ] a\n# 1 A\n",
            )
            self.assertEqual(
                selected_file,
                note.resolve().with_name("Delhaize_select.md"),
            )
            self.assertEqual(selected_file.read_text(encoding="utf-8"), expected)

    def test_select_with_write_updates_source_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            note = Path(temporary_dir) / "Delhaize.md"
            note.write_text("# 2 B\n- [ ] b\n- [ ] a\n# 1 A\n", encoding="utf-8")

            sorted_text, changed, selected_file = sort_markdown_file(
                note,
                write=True,
                select=True,
            )

            expected = "# 1 A\n# 2 B\n- [ ] a\n- [ ] b\n"
            self.assertTrue(changed)
            self.assertEqual(sorted_text, expected)
            self.assertEqual(note.read_text(encoding="utf-8"), expected)
            self.assertEqual(selected_file.read_text(encoding="utf-8"), expected)

    def test_selected_courses_text_keeps_categories_with_checked_products(self) -> None:
        text = """# 05 Fleurs
- [ ] Fleurs
## 20 Poisson
- [x] Cabillaud
- [ ] Crevette grise
- [X] Saumon
## 50 Laitage
- [ ] Beurre
## 80 Boisson NA
- [x] Coca
- [ ] Spa fruit
"""

        expected = """# 05 Fleurs
## 20 Poisson
- [x] Cabillaud
- [X] Saumon
## 80 Boisson NA
- [x] Coca
"""

        self.assertEqual(selected_courses_text(text), expected)

    def test_create_courses_file_writes_next_to_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            note = Path(temporary_dir) / "Delhaize_select.md"
            note.write_text(
                "# Courses\n## Fruits\n- [ ] Pomme\n- [x] Poire\n",
                encoding="utf-8",
            )

            courses_text, courses_file = create_courses_file(note)

            expected = "# Courses\n## Fruits\n- [x] Poire\n"
            self.assertEqual(courses_text, expected)
            self.assertEqual(
                courses_file,
                note.resolve().with_name("Delhaize_courses.md"),
            )
            self.assertEqual(courses_file.read_text(encoding="utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
