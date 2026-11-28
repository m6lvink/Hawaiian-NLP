import math

import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence
from utils import normalize


def encode(text, vocab, end=True):
    """Turn text into vocabulary indexes, with the end token added unless end is False."""
    mapping = {char: index for index, char in enumerate(vocab)}
    return [mapping.get(char, 3) for char in normalize(text)] + ([2] if end else [])



class Translator(nn.Module):
    """Character-level encoder-decoder with attention, English definition to Hawaiian word."""

    def __init__(self, input_size, output_size):
        super().__init__()
        self.input_embedding = nn.Embedding(input_size, 64, padding_idx=0)
        self.output_embedding = nn.Embedding(output_size, 64, padding_idx=0)
        self.encoder = nn.GRU(64, 128, batch_first=True, bidirectional=True)
        self.decoder = nn.GRU(64, 256, batch_first=True)
        self.projection = nn.Linear(512, output_size)

    def encode_source(self, inputs, lengths):
        embedded = self.input_embedding(inputs)
        packed = pack_padded_sequence(
            embedded, lengths.cpu(), batch_first=True, enforce_sorted=False
        )
        encoded, hidden = self.encoder(packed)
        encoded, _ = pad_packed_sequence(encoded, batch_first=True, total_length=inputs.shape[1])
        state = torch.cat([hidden[0], hidden[1]], dim=-1).unsqueeze(0)
        return encoded, state, inputs.ne(0)

    def decode_tokens(self, tokens, state, encoded, mask):
        decoded, state = self.decoder(self.output_embedding(tokens), state)
        attention = torch.bmm(decoded, encoded.transpose(1, 2)) / math.sqrt(256)
        attention = attention.masked_fill(~mask.unsqueeze(1), -1e9).softmax(dim=-1)
        context = torch.bmm(attention, encoded)
        return self.projection(torch.cat([decoded, context], dim=-1)), state

    def forward(self, inputs, lengths, targets):
        encoded, state, mask = self.encode_source(inputs, lengths)
        starts = torch.ones((targets.shape[0], 1), device=targets.device, dtype=torch.long)
        tokens = torch.cat([starts, targets[:, :-1]], dim=1)
        return self.decode_tokens(tokens, state, encoded, mask)[0]



def load_model(path, device):
    """Load a saved model and its checkpoint (vocabularies included) from a .pt file."""
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    model = Translator(len(checkpoint["inputVocab"]), len(checkpoint["outputVocab"]))
    # saved models still use the old camelCase layer names
    state = {
        key.replace("inputEmbedding", "input_embedding").replace(
            "outputEmbedding", "output_embedding"
        ): value
        for key, value in checkpoint["state"].items()
    }
    model.load_state_dict(state)
    model.to(device).eval()
    return model, checkpoint



@torch.no_grad()
def beam_search(model, english, input_vocab, output_vocab, device, width=10, max_length=81):
    """Return the top Hawaiian candidates for an English definition using beam search."""
    inputs = torch.tensor([encode(english, input_vocab)], dtype=torch.long, device=device)
    lengths = torch.tensor([inputs.shape[1]], dtype=torch.long)
    encoded, state, mask = model.encode_source(inputs, lengths)
    active = [([1], 0.0, state)]
    finished = []
    for _ in range(max_length):
        if not active:
            break
        tokens = torch.tensor([[item[0][-1]] for item in active], dtype=torch.long, device=device)
        states = torch.cat([item[2] for item in active], dim=1)
        logits, next_states = model.decode_tokens(
            tokens, states, encoded.expand(len(active), -1, -1), mask.expand(len(active), -1)
        )
        scores = logits[:, 0].log_softmax(dim=-1)
        scores[:, [0, 1, 3]] = -float("inf")
        values, indexes = scores.topk(min(width, len(output_vocab) - 3), dim=-1)
        proposals = []
        for row_index, (sequence, score, _) in enumerate(active):
            for value, token in zip(
                values[row_index].tolist(), indexes[row_index].tolist(), strict=True
            ):
                new_sequence, new_score = sequence + [token], score + value
                if token == 2:
                    if len(new_sequence) > 2:
                        finished.append((new_sequence, new_score))
                else:
                    proposals.append(
                        (
                            new_sequence,
                            new_score,
                            next_states[:, row_index : row_index + 1].contiguous(),
                        )
                    )
        active = sorted(proposals, key=lambda item: (-item[1], item[0]))[:width]
        unique_finished = {}
        for sequence, score in sorted(finished, key=lambda item: (-item[1], item[0])):
            word = normalize("".join(output_vocab[index] for index in sequence if index >= 4))
            if word and word not in unique_finished:
                unique_finished[word] = (sequence, score)
        finished = list(unique_finished.values())[:width]
        if len(finished) == width and (not active or active[0][1] <= finished[-1][1]):
            break
    candidates = []
    seen = set()
    for sequence, score in finished:
        word = "".join(output_vocab[index] for index in sequence if index >= 4).strip()
        if word and word not in seen:
            candidates.append(dict(hawaiian=word, score=score, method="characterSeq2seq"))
            seen.add(word)
    return candidates[:width]

