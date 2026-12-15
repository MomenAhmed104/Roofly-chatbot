from format import QueryResponse,ExtractedJSON
from format import SYSTEM_PROMPT, USER_PROMPT  
from format import ExtractedJSON
from core import settings
import json
from typing import Any, Dict, List, Union
from langchain.callbacks.base import AsyncCallbackHandler, BaseCallbackHandler
from langchain_core.outputs import LLMResult
import asyncio
import logging
from typing import List, Union
from openai import  AsyncOpenAI, NOT_GIVEN
from format import QueryResponse, ExtractedJSON
from functools import partial
from rapidfuzz import process, fuzz
import re
import pandas as pd

openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)    
logger = logging.getLogger(__name__)


def build_entity_map_and_sorted_names(csv_path):
    df = pd.read_csv(csv_path)
    entities = []
    for col in ['Project', 'Location', 'Developer']:
        for name in df[col].dropna().unique():
            name = str(name).strip()
            if name:
                entities.append((name, col))  # tuple: (entity, type)
    # Sort entities by length DESC to prioritize longer (more specific) matches
    entities.sort(key=lambda x: len(x[0]), reverse=True)
    return entities

# a small stoplist of short/common false positives – extend as needed
DEFAULT_STOPWORDS = {"view", "garden", "court", "tower", "park"}


# tweakable stop-words for one-word entities you never want to match
STOPWORDS = ["view", "garden", "court", "tower", "park","square","Street","Road","Avenue","Lane","Boulevard","Place","Alley","Drive","Way","villa","egypt", "want", "need", "i want","i need",
             "developer","compound","project","location","residential","commercial","office","building","unit","apartment","flat","house","group","property"]

def threshold_by_length(L: int) -> int:
    """Dynamic fuzz threshold based on name length."""
    if L <= 5:
        return 80
    elif L <= 15:
        return 85
    else:
        return 75

def highlight_entities(
    summary: str,
    entities: list[tuple[str, str]],
    min_word_len: int = 3,
) -> str:
    """
    1) Exact-match whole phrases first.
    2) Sliding-window fuzzy-match (even single-word typos).
    """
    # Precompute lowercase lookup
    name_map = {name.lower(): (name, ent_type) for name, ent_type in entities}
    names_lower = list(name_map.keys())
    # Prepare a punctuation-stripped version for boundary checks
    summary_clean = re.sub(r"[^\w\s]", " ", summary)
    tokens = summary_clean.split()
    max_window = max(len(name.split()) for name, _ in entities)

    highlighted = summary
    tagged = set()

    # 1) Exact whole-phrase matches
    for name_lower, (orig_name, ent_type) in name_map.items():
        # Skip if the entity is in STOPWORDS (case-insensitive)
        # print("🔴 orig_name",orig_name)
        # if orig_name.lower() in STOPWORDS:
        #     continue

        if re.search(rf"\b{re.escape(orig_name)}\b", summary_clean, re.IGNORECASE):
            if name_lower not in tagged:
                pat = re.compile(rf"\b{re.escape(orig_name)}\b", re.IGNORECASE)
                highlighted = pat.sub(f"[{ent_type}: {orig_name}]", highlighted)
                tagged.add(name_lower)
        # print("🔵 HIGHLIGHTED",highlighted)

    # Remove text between [] (including the brackets) to avoid fuzzy-matching already exact-matched entities
    summary_for_fuzzy = re.sub(r"\[[^\]]*\]", "", highlighted)

    # 2) Fuzzy sliding-window fallback
    # Collect all exact-matched spans to avoid fuzzy-matching them
    exact_matched_spans = []
    for name_lower, (orig_name, ent_type) in name_map.items():
        for match in re.finditer(rf"\b{re.escape(orig_name)}\b", summary_clean, re.IGNORECASE):
            exact_matched_spans.append(match.span())

    def is_span_overlapping(span, spans):
        return any(max(span[0], s[0]) < min(span[1], s[1]) for s in spans)

    for window in range(max_window, 0, -1):
        for i in range(len(tokens) - window + 1):
            phrase = " ".join(tokens[i : i + window])
            lower_ph = phrase.lower()
            # skip too-short or blacklisted single words
            if window == 1:
                if len(lower_ph) < min_word_len or lower_ph in STOPWORDS:
                    continue
            # skip if phrase is in STOPWORDS (case-insensitive)
            if lower_ph in STOPWORDS:
                # print(f"🟡🟡Skipping '{phrase}' as it is in STOPWORDS")
                continue
            # ensure it actually appears as a unit
            match_phrase = re.search(rf"\b{re.escape(phrase)}\b", summary_for_fuzzy, re.IGNORECASE)
            if not match_phrase:
                continue
            # skip if this span overlaps with any exact-matched span
            if is_span_overlapping(match_phrase.span(), exact_matched_spans):
                continue

            # find best fuzzy match among all entity names
            match = process.extractOne(lower_ph, names_lower, scorer=fuzz.ratio)
            if not match:
                continue
            name_lower_matched, score, _ = match
            if name_lower_matched in tagged:
                continue
            # Skip if the matched entity is in STOPWORDS (case-insensitive)
            if name_lower_matched in STOPWORDS:
                continue
            # print(f"⚠️⚠️Fuzzy match: '{phrase}' -> '{name_lower_matched}' (score: {score})")
            thresh = threshold_by_length(len(name_lower_matched))
            # print(f"Threshold for '{name_lower_matched}': {thresh}")
            if score < thresh:
                continue

            # highlight in original text
            orig_name, ent_type = name_map[name_lower_matched]
            pat = re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
            highlighted = pat.sub(f"[{ent_type}: {orig_name}]", highlighted)
            tagged.add(name_lower_matched)

    return highlighted


# # 
# ############################################################################################################# Embedding test ################################################################
# from openai import OpenAI
# import os
# import re
# import numpy as np
# from typing import List, Tuple
# from sklearn.neighbors import NearestNeighbors
# from sklearn.metrics.pairwise import cosine_similarity

# # 1) Instantiate the OpenAI client (v1+)
# client = OpenAI(api_key=os.getenv(settings.OPENAI_API_KEY))


# # Globals for lazy index build
# _entity_index_built = False
# _entity_names: List[str] = []
# _entity_types: List[str] = []
# _entity_embeddings: np.ndarray
# _entity_nn: NearestNeighbors

# SIMILARITY_THRESHOLD = 0.7  # cosine similarity cutoff


# def _build_entity_index(
#     entities: List[Tuple[str, str]],
#     embedding_model: str = "text-embedding-3-small"
# ):
#     """Batch-embed entity names and fit a cosine-based k-NN index."""
#     global _entity_index_built, _entity_names, _entity_types
#     global _entity_embeddings, _entity_nn

#     # Unzip names and types
#     _entity_names, _entity_types = zip(*entities)  # type: ignore

#     # Batch embed all entity names
#     resp = client.embeddings.create(
#         input=list(_entity_names),
#         model=embedding_model
#     )
#     # Stack embeddings into a NumPy array
#     _entity_embeddings = np.vstack([
#         (d.embedding if hasattr(d, "embedding") else d["embedding"])
#         for d in resp.data
#     ])

#     # Fit NearestNeighbors on cosine distance
#     _entity_nn = NearestNeighbors(n_neighbors=1, metric="cosine").fit(_entity_embeddings)
#     _entity_index_built = True

# def highlight_entities_LLM(
#     summary: str,
#     entities: List[Tuple[str, str]],
#     min_word_len: int = 2,
#     max_ngram: int = 5
# ) -> str:
#     """
#     1) Exact-match whole phrases first.
#     2) Sliding-window semantic-match via batch embeddings.
#     Only highlights the longest (most specific) entity for overlapping matches.
#     """
#     global _entity_index_built

#     # Build the embedding index on first invocation
#     if not _entity_index_built:
#         _build_entity_index(entities)

#     # Prepare cleaned text and tokens
#     summary_clean = re.sub(r"[^\w\s]", " ", summary)
#     tokens = summary_clean.split()
#     highlighted = summary

#     # Track already tagged spans to avoid nested/overlapping highlights
#     tagged_spans: list[Tuple[int, int]] = []

#     # --- Exact Matches (longest first) ---
#     # Sort entities by length descending to prioritize longer matches
#     sorted_entities = sorted(entities, key=lambda x: len(x[0]), reverse=True)
#     for name, ent_type in sorted_entities:
#         pattern = re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE)
#         for match in pattern.finditer(highlighted):
#             span = match.span()
#             # Check for overlap with already tagged spans
#             if any(max(span[0], s[0]) < min(span[1], s[1]) for s in tagged_spans):
#                 continue
#             tag = f"[{ent_type}: {name}]"
#             # Replace only this match
#             highlighted = highlighted[:span[0]] + tag + highlighted[span[1]:]
#             # Adjust all subsequent spans due to tag length change
#             tagged_spans = [
#                 (s[0] if s[0] < span[0] else s[0] + len(tag) - (span[1] - span[0]),
#                     s[1] if s[1] < span[0] else s[1] + len(tag) - (span[1] - span[0]))
#                 for s in tagged_spans
#             ]
#             tagged_spans.append((span[0], span[0] + len(tag)))

#     # --- Collect n-gram candidates not already tagged ---
#     candidates: List[str] = []
#     spans: List[Tuple[int, int]] = []
#     for window in range(max_ngram, 0, -1):
#         for i in range(len(tokens) - window + 1):
#             phrase = " ".join(tokens[i : i + window])
#             if len(phrase) < min_word_len:
#                 continue
#             match = re.search(re.escape(phrase), highlighted, re.IGNORECASE)
#             if not match:
#                 continue
#             span = match.span()
#             # Skip if overlaps with any tagged span
#             if any(max(span[0], s[0]) < min(span[1], s[1]) for s in tagged_spans):
#                 continue
#             candidates.append(phrase)
#             spans.append(span)

#     # --- Batch-embed and batch k-NN lookup ---
#     if candidates:
#         resp = client.embeddings.create(input=candidates, model="text-embedding-3-small")
#         phrase_embs = np.vstack([
#             (d.embedding if hasattr(d, "embedding") else d["embedding"])
#             for d in resp.data
#         ])
#         dists, idxs = _entity_nn.kneighbors(phrase_embs, return_distance=True)

#         # --- Highlight semantic matches above threshold ---
#         offset = 0
#         for (orig_span, dist, idx, phrase) in zip(spans, dists[:,0], idxs[:,0], candidates):
#             sim = 1 - dist
#             if sim < SIMILARITY_THRESHOLD:
#                 continue
#             ent_name = _entity_names[idx]
#             ent_type = _entity_types[idx]
#             # Only highlight if not already tagged (by span)
#             span = (orig_span[0] + offset, orig_span[1] + offset)
#             if any(max(span[0], s[0]) < min(span[1], s[1]) for s in tagged_spans):
#                 continue
#             tag = f"[{ent_type}: {ent_name}]"
#             highlighted = highlighted[:span[0]] + tag + highlighted[span[1]:]
#             tagged_spans.append((span[0], span[0] + len(tag)))
#             offset += len(tag) - (span[1] - span[0])

#     return highlighted

# ############################################################################################################# Embedding test ################################################################

class MyCustomSyncHandler(BaseCallbackHandler):
    def on_llm_new_token(self, token: str, **kwargs) -> None:
        logger.debug(f"Token received: {token}")


class MyCustomAsyncHandler(AsyncCallbackHandler):
    async def on_chat_model_start(self, serialized: Dict[str, Any], prompts: List[str], **kwargs: Any) -> None:
        logger.info("LLM processing started...")
        await asyncio.sleep(0.1)  # Simulate async task
        logger.info("Preparation done.")

    async def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        logger.info("LLM processing completed.")
        await asyncio.sleep(0.1)  # Simulate async task
        logger.info("Cleanup done.")

class DictFilter:
    def __init__(self, data: Dict):
        self.orig_data = data['data']
        self.filtered_data = {}
        self.filtered_data['data'] = {}
        self.filtered_data['success'] = data['success']
        self.filtered_data['error'] = data['error']
        
    def _is_about_real_estate(self):
        return self.orig_data['about_real_estate']
    
    def filter_dict(self):
        filtered_dict = {}
        filtered_dict['about_real_estate'] = self._is_about_real_estate()
        # get looking_for_property 
        if self.orig_data.get('about_real_estate', None):
            filtered_dict['looking_for_property'] = bool(self.orig_data['looking_for_property'])

        property_specs = {}
        
        if self._is_about_real_estate():
            property_specs.update({k: v for k, v in self.orig_data.items() if v is not None})
            del property_specs['about_real_estate']
            del property_specs['looking_for_property']
            
            if property_specs.get('property_type', None):
                property_specs['property_type'] = [k for k, v in property_specs['property_type'].items() if v]
                if not property_specs['property_type']:
                    del property_specs['property_type']
            
            if property_specs.get('listing_type', None):
                property_specs['listing_type'] = [{k: v} for k, v in property_specs['listing_type'].items() if v]
                
                # property_specs['listing_type'] = [d if 'for_rent' in d else list(d.keys())[0]  for d in property_specs['listing_type']]
                if not property_specs['listing_type']:
                    property_specs['listing_type'] = [{'primary_sale': True}]
                    
                    
            ## if they want to assume the listing type, uncomment the following code ##
            # else:
            #     property_specs['listing_type'] = [{'primary_sale': True}, {'resale': True}]
            
            if len(property_specs)==1 and property_specs.get('listing_type', None):
                del property_specs['listing_type']
                # property_specs = None
        
        
        filtered_dict['property_specs'] = property_specs
        self.filtered_data['data'] = filtered_dict
        return self.filtered_data

class PropertyChain:
    def __init__(self):
        # Initialize the parser (which converts a JSON string into an ExtractedJSON instance)
        self.parser = json

        # Build the system message using the JSON schema of ExtractedJSON
        json_schema = ExtractedJSON.model_json_schema()
        formatted_schema = json.dumps(json_schema, indent=2)
        escaped_schema = formatted_schema.replace("{", "{{").replace("}", "}}")
        self.system_message = SYSTEM_PROMPT.format(json_schema=escaped_schema)
        
        # Save the user prompt template (assumed to have the proper placeholders)
        self.prompt_template = USER_PROMPT
        
        # Set up the LLM parameters
        self.model_name = settings.MODEL_NAME
        self.temperature = 0.0
        self.response_format = ExtractedJSON  # This is passed to the API for formatting
        
        # Use your async OpenAI client (should be an instance of AsyncOpenAI or similar)
        self.client = openai_client

        self.completion_parser = partial(
            self.client.beta.chat.completions.parse,
            model=self.model_name,
            temperature=self.temperature,
            response_format=self.response_format
        )

    async def get_completion(self, messages: List[dict]) -> str:
        """
        Calls the preconfigured OpenAI endpoint with the given messages and returns
        the content of the first completion message.
        """
        # Now only 'messages' needs to be passed to the API.
        completion = await self.completion_parser(messages=messages)
        result = completion.choices[0].message
        return result.content


    async def format_user_message(self, template: str, text: Union[str, dict]) -> str:
        """
        Formats the user prompt. If `text` is a string it will be inserted as a positional
        argument; if a dict, it is expanded as keyword arguments.
        """
        if isinstance(text, str):
            return template.format(text)
        elif isinstance(text, dict):
            return template.format(**text)

    async def format_one_example(self, user_template: str, text: Union[str, dict], system_message: str) -> dict:
        """
        Creates the message payload with a system message and a formatted user prompt.
        """
        return {
            "messages": [
                {
                    "role": "system",
                    "content": system_message
                },
                {
                    "role": "user",
                    "content": await self.format_user_message(user_template, text)
                }
            ]
        }

    async def extract_info(self, text: Union[str, dict]) -> str:
        """
        Uses the prompt template and system message to create a chat message list,
        then calls the OpenAI API to get a completion.
        """
        logger.info(f"Extracting information from the user query: {text}")
        # Prepare the messages to send to the LLM.
        messages_payload = await self.format_one_example(self.prompt_template, text, self.system_message)
        messages = messages_payload["messages"]
        # Call the API.
        result = await self.get_completion(messages)
        logger.info(f"LLM response received successfully: {result}")
        return result

    async def extract(self, query: str) -> QueryResponse:
        """
        Calls the extraction routine and then parses the raw response (a JSON string)
        into an ExtractedJSON model using the parser.
        """
        raw_result = await self.extract_info(query)
        # Parse the LLM’s raw response into a structured model.
        parsed_result = self.parser.loads(raw_result)
        temp = QueryResponse(success=True, data=parsed_result)
        return QueryResponse(success=True, data=parsed_result)

    async def gen_extracted_info(self, query: str) -> QueryResponse:
        """
        Wraps the extract() method and applies additional filtering if needed.
        (Here, we filter the dictionary representation of the parsed model.)
        """
        extracted_info = await self.extract(query)
        info_filtered = DictFilter(extracted_info.model_dump()).filter_dict()
        return info_filtered
    
