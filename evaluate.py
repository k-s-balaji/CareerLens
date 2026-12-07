import argparse
import logging
from pathlib import Path

from app import evaluation, settings


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="Label jobs and evaluate the matching score")
    parser.add_argument("--eval-dir", default="eval")
    commands = parser.add_subparsers(dest="command", required=True)

    export = commands.add_parser("export", help="write a sheet of jobs to label for one resume")
    export.add_argument("resume", help="path to the resume file (pdf or txt)")
    export.add_argument("--roles", required=True, help="job titles used in the app, comma separated")
    export.add_argument("--count", type=int, default=40)

    report = commands.add_parser("report", help="compare the scoring formulas on the labelled data")
    report.add_argument("--test", default="", help="resume names kept aside as the test set, comma separated")
    report.add_argument("--k", type=int, default=5)

    args = parser.parse_args()

    if args.command == "export":
        roles = [role.strip() for role in args.roles.split(",") if role.strip()]
        try:
            path, written = evaluation.export_for_labelling(args.resume, roles, args.count, args.eval_dir)
        except ValueError as error:
            print("Problem:", error)
            return
        print("Wrote", written, "jobs to", path)
        print("Open it in Excel or a text editor and fill the relevance column:")
        print("  0 = not a job this person should apply to")
        print("  1 = a job this person could reasonably apply to")
        print("  2 = a very good fit")
        print("Label by reading the job, without looking at any scores.")
        print("Copy the resume file into", Path(args.eval_dir) / "resumes", "with the same name as the csv.")
        return

    try:
        data = evaluation.load_eval_data(args.eval_dir)
        tests = [name.strip() for name in args.test.split(",") if name.strip()]
        result = evaluation.compare(data, tests or None, k=args.k)
    except ValueError as error:
        print("Problem:", error)
        return

    text = evaluation.format_report(result)
    print(text)
    out_path = Path(args.eval_dir) / "report.txt"
    out_path.write_text(text, encoding="utf-8")
    print()
    print("Saved to", out_path)


if __name__ == "__main__":
    main()
