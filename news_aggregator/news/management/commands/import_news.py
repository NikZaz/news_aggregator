from django.core.management.base import BaseCommand, CommandError

from news.feeds import SOURCES, FeedError, import_source


class Command(BaseCommand):
    help = "Импорт заголовков и анонсов из RSS"

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=SOURCES)
        parser.add_argument("--limit", type=int, default=20)

    def handle(self, *args, **options):
        if not 1 <= options["limit"] <= 100:
            raise CommandError("Выберите от 1 до 100 записей на источник.")
        errors = []
        for source in [options["source"]] if options["source"] else SOURCES:
            try:
                added = import_source(source, options["limit"])
                self.stdout.write(f"{source} +{added}")
            except FeedError as error:
                errors.append(str(error))
        if errors:
            raise CommandError(", ".join(errors))
