from django.core.management.base import BaseCommand

from apps.ai_engine import rag


class Command(BaseCommand):
    help = "Embed the emergency protocols in apps/ai_engine/protocols into ChromaDB."

    def add_arguments(self, parser):
        parser.add_argument("--query", help="Run a test search after indexing, e.g. --query 'smell of gas in kitchen'")

    def handle(self, *args, **options):
        collection = rag.get_collection()
        count = rag.build_index(collection)
        self.stdout.write(self.style.SUCCESS(f"Indexed {count} protocols into '{rag.COLLECTION_NAME}'."))

        if options.get("query"):
            for match in rag.retrieve_protocols(options["query"], collection=collection):
                self.stdout.write(f"  {match['distance']:.3f}  {match['title']}")
