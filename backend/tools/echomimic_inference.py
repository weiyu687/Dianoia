"""Run the pinned EchoMimicV2 CLI with bounded pose-encoding memory."""

from pathlib import Path
import sys


def main():
    entry = Path(sys.argv.pop(1)).resolve()
    sys.path.insert(0, str(entry.parent))
    import infer

    class BatchedPoseEncoder(infer.PoseEncoder):
        def forward(self, conditioning):
            # Upstream applies 2D spatial convolutions to each frame. Batching
            # those operations preserves temporal context in the denoising model.
            frame_count = conditioning.shape[2]
            batch_size = 8
            if frame_count <= batch_size:
                return super().forward(conditioning)
            first = super().forward(conditioning[:, :, :batch_size])
            encoded = first.new_empty((*first.shape[:2], frame_count, *first.shape[3:]))
            encoded[:, :, :batch_size] = first
            for start in range(batch_size, frame_count, batch_size):
                stop = min(start + batch_size, frame_count)
                encoded[:, :, start:stop] = super().forward(conditioning[:, :, start:stop])
            return encoded

    infer.PoseEncoder = BatchedPoseEncoder
    infer.main()


if __name__ == "__main__":
    main()
