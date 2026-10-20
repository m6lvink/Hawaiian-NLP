import math

import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence
from utils import normalize


def encode(text, vocab, end=True):
    mapping = {char: index for index, char in enumerate(vocab)}
    return [mapping.get(char, 3) for char in normalize(text)] + ([2] if end else [])



class Translator(nn.Module):
    def __init__(self, inputSize, outputSize):
        super().__init__()
        self.inputEmbedding = nn.Embedding(inputSize, 64, padding_idx=0)
        self.outputEmbedding = nn.Embedding(outputSize, 64, padding_idx=0)
        self.encoder = nn.GRU(64, 128, batch_first=True, bidirectional=True)
        self.decoder = nn.GRU(64, 256, batch_first=True)
        self.projection = nn.Linear(512, outputSize)

    def encodeSource(self, inputs, lengths):
        embedded = self.inputEmbedding(inputs)
        packed = pack_padded_sequence(
            embedded, lengths.cpu(), batch_first=True, enforce_sorted=False
        )
        encoded, hidden = self.encoder(packed)
        encoded, _ = pad_packed_sequence(encoded, batch_first=True, total_length=inputs.shape[1])
        state = torch.cat([hidden[0], hidden[1]], dim=-1).unsqueeze(0)
        return encoded, state, inputs.ne(0)

    def decodeTokens(self, tokens, state, encoded, mask):
        decoded, state = self.decoder(self.outputEmbedding(tokens), state)
        attention = torch.bmm(decoded, encoded.transpose(1, 2)) / math.sqrt(256)
        attention = attention.masked_fill(~mask.unsqueeze(1), -1e9).softmax(dim=-1)
        context = torch.bmm(attention, encoded)
        return self.projection(torch.cat([decoded, context], dim=-1)), state

    def forward(self, inputs, lengths, targets):
        encoded, state, mask = self.encodeSource(inputs, lengths)
        starts = torch.ones((targets.shape[0], 1), device=targets.device, dtype=torch.long)
        tokens = torch.cat([starts, targets[:, :-1]], dim=1)
        return self.decodeTokens(tokens, state, encoded, mask)[0]



def loadModel(path, device):
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    model = Translator(len(checkpoint["inputVocab"]), len(checkpoint["outputVocab"]))
    model.load_state_dict(checkpoint["state"])
    model.to(device).eval()
    return model, checkpoint



@torch.no_grad()
def beamSearch(model, english, inputVocab, outputVocab, device, width=10, maxLength=81):
    inputs = torch.tensor([encode(english, inputVocab)], dtype=torch.long, device=device)
    lengths = torch.tensor([inputs.shape[1]], dtype=torch.long)
    encoded, state, mask = model.encodeSource(inputs, lengths)
    active = [([1], 0.0, state)]
    finished = []
    for _ in range(maxLength):
        if not active:
            break
        tokens = torch.tensor([[item[0][-1]] for item in active], dtype=torch.long, device=device)
        states = torch.cat([item[2] for item in active], dim=1)
        logits, nextStates = model.decodeTokens(
            tokens, states, encoded.expand(len(active), -1, -1), mask.expand(len(active), -1)
        )
        scores = logits[:, 0].log_softmax(dim=-1)
        scores[:, [0, 1, 3]] = -float("inf")
        values, indexes = scores.topk(min(width, len(outputVocab) - 3), dim=-1)
        proposals = []
        for rowIndex, (sequence, score, _) in enumerate(active):
            for value, token in zip(
                values[rowIndex].tolist(), indexes[rowIndex].tolist(), strict=True
            ):
                newSequence, newScore = sequence + [token], score + value
                if token == 2:
                    if len(newSequence) > 2:
                        finished.append((newSequence, newScore))
                else:
                    proposals.append(
                        (newSequence, newScore, nextStates[:, rowIndex : rowIndex + 1].contiguous())
                    )
        active = sorted(proposals, key=lambda item: (-item[1], item[0]))[:width]
        uniqueFinished = {}
        for sequence, score in sorted(finished, key=lambda item: (-item[1], item[0])):
            word = normalize("".join(outputVocab[index] for index in sequence if index >= 4))
            if word and word not in uniqueFinished:
                uniqueFinished[word] = (sequence, score)
        finished = list(uniqueFinished.values())[:width]
        if len(finished) == width and (not active or active[0][1] <= finished[-1][1]):
            break
    candidates = []
    seen = set()
    for sequence, score in finished:
        word = "".join(outputVocab[index] for index in sequence if index >= 4).strip()
        if word and word not in seen:
            candidates.append(dict(hawaiian=word, score=score, method="characterSeq2seq"))
            seen.add(word)
    return candidates[:width]

