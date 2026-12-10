"""iOS 디자인: 둥근 모서리, 회색 원 버튼, 캡슐 모양 서식 바, 둥근 체크 상자.

디자인 스타일이 "ios"(색 테마의 강조색) 또는 "ios_mono"(흑백: 강조는 검정, 다크에서는 흰색)일 때
ui/modern_style.py 의 apply_* 함수가 같은 이름의 이 파일 함수로 넘어옵니다.
여기에 없는 함수는 modern_style 의 것을 그대로 쓰되, 모서리 둥글기(modern_style.r)와 강조색만 iOS 값으로 바뀝니다.
흑백은 색 테마 팔레트의 강조색을 글자색으로 바꿔서 만듭니다. (ui/themes.py 의 app_palette / memo_palette)
"""
