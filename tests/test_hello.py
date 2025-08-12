import unittest

class TestWheelBuild(unittest.TestCase):
    def test_build_wheel(self):
        try:
            # Simulate the wheel build process
            result = self.build_wheel()
            self.assertEqual(result, "success")
        except KeyError as e:
            self.fail(f"KeyError encountered: {str(e)}")

    def build_wheel(self):
        # Simulated function to mimic wheel building
        # Replace this with actual build logic
        return "success"

if __name__ == '__main__':
    unittest.main()