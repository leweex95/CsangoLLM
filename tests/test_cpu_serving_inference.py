"""CPU serving checks with synthetic Transformers and Torch modules."""

import sys
import unittest
from unittest.mock import MagicMock, patch

from csango_llm.orchestration.runner import MODELS
from csango_llm.selection.gpu_inference import GIB, BaseInference, require_cpu_capacity


def config(key="qwen17"):
    model, revision = MODELS[key]
    return {"model_id": model, "revision": revision}


class CpuServingTest(unittest.TestCase):
    def setUp(self):
        self.torch = MagicMock()
        self.torch.cuda.is_available.return_value = False
        self.transformers = MagicMock()
        self.tokenizer = self.transformers.AutoTokenizer.from_pretrained.return_value
        self.tokenizer.decode.return_value = "fixture translation"
        self.inputs = self.tokenizer.apply_chat_template.return_value
        self.inputs.shape = (1, 10)
        self.inputs.to.return_value = self.inputs
        self.modules = patch.dict(
            sys.modules, {"torch": self.torch, "transformers": self.transformers}
        )
        self.modules.start()

    def tearDown(self):
        self.modules.stop()

    @patch("csango_llm.selection.gpu_inference.available_memory", return_value=12 * GIB)
    def test_auto_cpu_is_cached_and_bounded(self, memory):
        model = BaseInference(config())
        self.assertTrue(model.cpu)
        self.assertEqual(model.target, "cpu")
        self.torch.set_num_threads.assert_called_once()
        self.transformers.BitsAndBytesConfig.assert_not_called()
        kwargs = self.transformers.AutoModelForCausalLM.from_pretrained.call_args.kwargs
        self.assertTrue(kwargs["local_files_only"])
        self.assertFalse(kwargs["trust_remote_code"])
        self.assertEqual(kwargs["revision"], config()["revision"])
        self.assertEqual(model("source", {"max_new_tokens": 64, "do_sample": False}),
                         "fixture translation")
        self.inputs.to.assert_called_with("cpu")
        with self.assertRaises(ValueError):
            model("source", {"max_new_tokens": 129, "do_sample": False})
        self.inputs.shape = (1, 1025)
        with self.assertRaises(ValueError):
            model("source", {"max_new_tokens": 64, "do_sample": False})

    def test_explicit_cuda_does_not_fall_back(self):
        with self.assertRaises(RuntimeError):
            BaseInference(config(), device=0)
        self.transformers.AutoModelForCausalLM.from_pretrained.assert_not_called()

    @patch("csango_llm.selection.gpu_inference.available_memory", return_value=12 * GIB)
    def test_unknown_and_large_models_rejected(self, memory):
        with self.assertRaises(ValueError):
            require_cpu_capacity({"model_id": "unknown", "revision": "a" * 40})
        with self.assertRaises(RuntimeError):
            require_cpu_capacity(config("qwen4"))
        self.transformers.AutoModelForCausalLM.from_pretrained.assert_not_called()

    def test_explicit_cuda_keeps_nf4(self):
        self.torch.cuda.is_available.return_value = True
        self.torch.cuda.device_count.return_value = 1
        model = BaseInference(config(), device=0)
        self.assertFalse(model.cpu)
        self.assertEqual(model.target, "cuda:0")
        self.transformers.BitsAndBytesConfig.assert_called_once()


if __name__ == "__main__":
    unittest.main()
