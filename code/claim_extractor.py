import re

class ClaimExtractor:
    """
    Parses chat transcripts to identify the claimed object, target part, and damage type.
    """

    @staticmethod
    def extract_claim(user_claim_text, claim_object):
        """
        Processes conversation and extracts claimed part and damage type.
        Supports car, laptop, and package claims.
        """
        text = user_claim_text.lower()
        
        # Clean transcript separators to evaluate turn order
        turns = [t.strip() for t in re.split(r"\||customer:|support:|agent:|cliente:|soporte:", text) if t.strip()]
        
        # Look for the last mention of the claimed part
        part = "unknown"
        issue = "unknown"

        # Define part list by object type
        if claim_object == "car":
            allowed_parts = ["front_bumper", "rear_bumper", "door", "hood", "windshield", "side_mirror", "headlight", "taillight", "fender", "quarter_panel", "body", "unknown"]
            # Look for synonyms from the end of the turns to handle verbose/meandering conversations
            for turn in reversed(turns):
                found_part = ClaimExtractor._find_car_part(turn)
                if found_part:
                    part = found_part
                    break
            # Find issue
            for turn in reversed(turns):
                found_issue = ClaimExtractor._find_issue_type(turn, "car")
                if found_issue:
                    issue = found_issue
                    break

        elif claim_object == "laptop":
            allowed_parts = ["screen", "keyboard", "trackpad", "hinge", "lid", "corner", "port", "base", "body", "unknown"]
            for turn in reversed(turns):
                found_part = ClaimExtractor._find_laptop_part(turn)
                if found_part:
                    part = found_part
                    break
            for turn in reversed(turns):
                found_issue = ClaimExtractor._find_issue_type(turn, "laptop")
                if found_issue:
                    issue = found_issue
                    break

        elif claim_object == "package":
            allowed_parts = ["box", "package_corner", "package_side", "seal", "label", "contents", "item", "unknown"]
            for turn in reversed(turns):
                found_part = ClaimExtractor._find_package_part(turn)
                if found_part:
                    part = found_part
                    break
            for turn in reversed(turns):
                found_issue = ClaimExtractor._find_issue_type(turn, "package")
                if found_issue:
                    issue = found_issue
                    break

        return {
            "claimed_part": part,
            "claimed_issue": issue
        }

    @staticmethod
    def _find_car_part(text):
        if "front bumper" in text or "parachoques delantero" in text:
            return "front_bumper"
        if "rear bumper" in text or "back bumper" in text or "parachoques trasero" in text or "parachoques de atras" in text:
            return "rear_bumper"
        if "windshield" in text or "front glass" in text or "parabrisas" in text:
            return "windshield"
        if "side mirror" in text or "retrovisor" in text or "left mirror" in text or "mirror" in text:
            return "side_mirror"
        if "headlight" in text or "faro" in text:
            return "headlight"
        if "taillight" in text or "back light" in text or "rear light" in text or "luz trasera" in text:
            return "taillight"
        if "door panel" in text or "door" in text or "puerta" in text:
            return "door"
        if "hood" in text or "capot" in text:
            return "hood"
        if "fender" in text:
            return "fender"
        if "quarter panel" in text:
            return "quarter_panel"
        if "body" in text or "panel" in text:
            return "body"
        
        # Fallback to loose bumper matching
        if "bumper" in text:
            if "front" in text:
                return "front_bumper"
            return "rear_bumper"  # default bumper
        return None

    @staticmethod
    def _find_laptop_part(text):
        if "screen" in text or "display" in text or "pantalla" in text:
            return "screen"
        if "keyboard" in text or "keys" in text or "teclado" in text or "teclas" in text:
            return "keyboard"
        if "trackpad" in text or "touchpad" in text:
            return "trackpad"
        if "hinge" in text or "bisagra" in text:
            return "hinge"
        if "lid" in text or "cover" in text or "tapa" in text:
            return "lid"
        if "corner" in text or "esquina" in text:
            return "corner"
        if "port" in text:
            return "port"
        if "base" in text:
            return "base"
        if "body" in text:
            return "body"
        return None

    @staticmethod
    def _find_package_part(text):
        if "seal" in text or "tape" in text or "cinta" in text:
            return "seal"
        if "label" in text or "etiqueta" in text:
            return "label"
        if "contents" in text or "product" in text or "item" in text or "articulo" in text or "producto" in text:
            return "contents"
        if "corner" in text or "esquina" in text:
            return "package_corner"
        if "side" in text or "surface" in text:
            return "package_side"
        if "box" in text or "package" in text or "caja" in text or "parcel" in text:
            # check corner
            if "corner" in text or "esquina" in text:
                return "package_corner"
            if "side" in text:
                return "package_side"
            return "box"
        return None

    @staticmethod
    def _find_issue_type(text, object_type):
        text = text.lower()
        if "dent" in text or "abolladura" in text or "bump" in text or "crush" in text or "dab" in text or "crease" in text:
            if object_type == "package":
                return "crushed_packaging"
            return "dent"
        if "scratch" in text or "scrape" in text or "rayon" in text or "mark" in text or "scraped" in text:
            return "scratch"
        if "crack" in text or "shatter" in text or "grieta" in text or "romper" in text:
            if object_type == "package":
                return "torn_packaging"
            return "crack"
        if "broken" in text or "missing" in text or "toot" in text or "broke" in text:
            return "broken_part"
        if "stain" in text or "oil" in text or "mancha" in text or "dirty" in text:
            return "stain"
        if "water" in text or "wet" in text or "agua" in text or "rain" in text or "liquid" in text:
            return "water_damage"
        if "torn" in text or "open" in text or "flap" in text:
            return "torn_packaging"
        return None
