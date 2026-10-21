# Generated from grammar/CVML.g4 by ANTLR 4.13.2
# encoding: utf-8
from antlr4 import *
from io import StringIO
import sys
if sys.version_info[1] > 5:
	from typing import TextIO
else:
	from typing.io import TextIO

def serializedATN():
    return [
        4,1,31,157,2,0,7,0,2,1,7,1,2,2,7,2,2,3,7,3,2,4,7,4,2,5,7,5,2,6,7,
        6,2,7,7,7,2,8,7,8,2,9,7,9,2,10,7,10,1,0,3,0,24,8,0,1,0,5,0,27,8,
        0,10,0,12,0,30,9,0,1,0,1,0,1,1,1,1,1,1,1,1,1,2,1,2,3,2,40,8,2,1,
        2,1,2,5,2,44,8,2,10,2,12,2,47,9,2,1,2,1,2,1,3,1,3,3,3,53,8,3,1,4,
        1,4,1,4,1,4,1,4,1,5,1,5,1,5,3,5,63,8,5,1,5,5,5,66,8,5,10,5,12,5,
        69,9,5,1,5,1,5,1,6,1,6,1,6,1,6,1,6,5,6,78,8,6,10,6,12,6,81,9,6,1,
        6,1,6,1,7,1,7,1,7,1,7,1,8,1,8,1,8,1,8,1,8,5,8,94,8,8,10,8,12,8,97,
        9,8,3,8,99,8,8,1,8,3,8,102,8,8,1,9,1,9,1,9,1,9,1,9,1,9,5,9,110,8,
        9,10,9,12,9,113,9,9,1,9,1,9,1,9,1,9,1,9,1,9,5,9,121,8,9,10,9,12,
        9,124,9,9,1,9,1,9,1,9,1,9,1,9,1,9,5,9,132,8,9,10,9,12,9,135,9,9,
        1,9,3,9,138,8,9,1,10,1,10,1,10,1,10,1,10,1,10,1,10,5,10,147,8,10,
        10,10,12,10,150,9,10,3,10,152,8,10,1,10,3,10,155,8,10,1,10,0,0,11,
        0,2,4,6,8,10,12,14,16,18,20,0,2,1,0,11,17,1,0,19,20,167,0,23,1,0,
        0,0,2,33,1,0,0,0,4,37,1,0,0,0,6,52,1,0,0,0,8,54,1,0,0,0,10,59,1,
        0,0,0,12,72,1,0,0,0,14,84,1,0,0,0,16,101,1,0,0,0,18,137,1,0,0,0,
        20,154,1,0,0,0,22,24,3,2,1,0,23,22,1,0,0,0,23,24,1,0,0,0,24,28,1,
        0,0,0,25,27,3,4,2,0,26,25,1,0,0,0,27,30,1,0,0,0,28,26,1,0,0,0,28,
        29,1,0,0,0,29,31,1,0,0,0,30,28,1,0,0,0,31,32,5,0,0,1,32,1,1,0,0,
        0,33,34,5,10,0,0,34,35,5,25,0,0,35,36,5,1,0,0,36,3,1,0,0,0,37,39,
        7,0,0,0,38,40,5,28,0,0,39,38,1,0,0,0,39,40,1,0,0,0,40,41,1,0,0,0,
        41,45,5,2,0,0,42,44,3,6,3,0,43,42,1,0,0,0,44,47,1,0,0,0,45,43,1,
        0,0,0,45,46,1,0,0,0,46,48,1,0,0,0,47,45,1,0,0,0,48,49,5,3,0,0,49,
        5,1,0,0,0,50,53,3,8,4,0,51,53,3,10,5,0,52,50,1,0,0,0,52,51,1,0,0,
        0,53,7,1,0,0,0,54,55,5,27,0,0,55,56,5,4,0,0,56,57,3,20,10,0,57,58,
        5,1,0,0,58,9,1,0,0,0,59,62,5,18,0,0,60,63,5,28,0,0,61,63,3,12,6,
        0,62,60,1,0,0,0,62,61,1,0,0,0,63,67,1,0,0,0,64,66,3,18,9,0,65,64,
        1,0,0,0,66,69,1,0,0,0,67,65,1,0,0,0,67,68,1,0,0,0,68,70,1,0,0,0,
        69,67,1,0,0,0,70,71,5,1,0,0,71,11,1,0,0,0,72,73,5,27,0,0,73,74,5,
        5,0,0,74,79,3,14,7,0,75,76,5,6,0,0,76,78,3,14,7,0,77,75,1,0,0,0,
        78,81,1,0,0,0,79,77,1,0,0,0,79,80,1,0,0,0,80,82,1,0,0,0,81,79,1,
        0,0,0,82,83,5,7,0,0,83,13,1,0,0,0,84,85,5,27,0,0,85,86,5,4,0,0,86,
        87,3,16,8,0,87,15,1,0,0,0,88,102,5,28,0,0,89,98,5,8,0,0,90,95,5,
        28,0,0,91,92,5,6,0,0,92,94,5,28,0,0,93,91,1,0,0,0,94,97,1,0,0,0,
        95,93,1,0,0,0,95,96,1,0,0,0,96,99,1,0,0,0,97,95,1,0,0,0,98,90,1,
        0,0,0,98,99,1,0,0,0,99,100,1,0,0,0,100,102,5,9,0,0,101,88,1,0,0,
        0,101,89,1,0,0,0,102,17,1,0,0,0,103,138,7,1,0,0,104,105,5,21,0,0,
        105,106,5,5,0,0,106,111,5,28,0,0,107,108,5,6,0,0,108,110,5,28,0,
        0,109,107,1,0,0,0,110,113,1,0,0,0,111,109,1,0,0,0,111,112,1,0,0,
        0,112,114,1,0,0,0,113,111,1,0,0,0,114,138,5,7,0,0,115,116,5,22,0,
        0,116,117,5,5,0,0,117,122,5,28,0,0,118,119,5,6,0,0,119,121,5,28,
        0,0,120,118,1,0,0,0,121,124,1,0,0,0,122,120,1,0,0,0,122,123,1,0,
        0,0,123,125,1,0,0,0,124,122,1,0,0,0,125,138,5,7,0,0,126,127,5,23,
        0,0,127,128,5,5,0,0,128,133,5,28,0,0,129,130,5,6,0,0,130,132,5,28,
        0,0,131,129,1,0,0,0,132,135,1,0,0,0,133,131,1,0,0,0,133,134,1,0,
        0,0,134,136,1,0,0,0,135,133,1,0,0,0,136,138,5,7,0,0,137,103,1,0,
        0,0,137,104,1,0,0,0,137,115,1,0,0,0,137,126,1,0,0,0,138,19,1,0,0,
        0,139,155,5,28,0,0,140,155,5,26,0,0,141,155,5,24,0,0,142,151,5,8,
        0,0,143,148,5,28,0,0,144,145,5,6,0,0,145,147,5,28,0,0,146,144,1,
        0,0,0,147,150,1,0,0,0,148,146,1,0,0,0,148,149,1,0,0,0,149,152,1,
        0,0,0,150,148,1,0,0,0,151,143,1,0,0,0,151,152,1,0,0,0,152,153,1,
        0,0,0,153,155,5,9,0,0,154,139,1,0,0,0,154,140,1,0,0,0,154,141,1,
        0,0,0,154,142,1,0,0,0,155,21,1,0,0,0,18,23,28,39,45,52,62,67,79,
        95,98,101,111,122,133,137,148,151,154
    ]

class CVMLParser ( Parser ):

    grammarFileName = "CVML.g4"

    atn = ATNDeserializer().deserialize(serializedATN())

    decisionsToDFA = [ DFA(ds, i) for i, ds in enumerate(atn.decisionToState) ]

    sharedContextCache = PredictionContextCache()

    literalNames = [ "<INVALID>", "';'", "'{'", "'}'", "':'", "'('", "','", 
                     "')'", "'['", "']'", "'cvml'", "'person'", "'education'", 
                     "'experience'", "'project'", "'skills'", "'award'", 
                     "'view'", "'claim'", "'claimed'", "'verified'", "'evidence'", 
                     "'uses'", "'tagged'", "'present'" ]

    symbolicNames = [ "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "<INVALID>", "<INVALID>", 
                      "<INVALID>", "<INVALID>", "CVML", "PERSON", "EDUCATION", 
                      "EXPERIENCE", "PROJECT", "SKILLS", "AWARD", "VIEW", 
                      "CLAIM", "CLAIMED", "VERIFIED", "EVIDENCE", "USES", 
                      "TAGGED", "PRESENT", "VERSION", "DATE", "IDENT", "STRING", 
                      "LINE_COMMENT", "BLOCK_COMMENT", "WS" ]

    RULE_document = 0
    RULE_header = 1
    RULE_block = 2
    RULE_member = 3
    RULE_field = 4
    RULE_claim = 5
    RULE_composed = 6
    RULE_slot = 7
    RULE_slotvalue = 8
    RULE_attr = 9
    RULE_value = 10

    ruleNames =  [ "document", "header", "block", "member", "field", "claim", 
                   "composed", "slot", "slotvalue", "attr", "value" ]

    EOF = Token.EOF
    T__0=1
    T__1=2
    T__2=3
    T__3=4
    T__4=5
    T__5=6
    T__6=7
    T__7=8
    T__8=9
    CVML=10
    PERSON=11
    EDUCATION=12
    EXPERIENCE=13
    PROJECT=14
    SKILLS=15
    AWARD=16
    VIEW=17
    CLAIM=18
    CLAIMED=19
    VERIFIED=20
    EVIDENCE=21
    USES=22
    TAGGED=23
    PRESENT=24
    VERSION=25
    DATE=26
    IDENT=27
    STRING=28
    LINE_COMMENT=29
    BLOCK_COMMENT=30
    WS=31

    def __init__(self, input:TokenStream, output:TextIO = sys.stdout):
        super().__init__(input, output)
        self.checkVersion("4.13.2")
        self._interp = ParserATNSimulator(self, self.atn, self.decisionsToDFA, self.sharedContextCache)
        self._predicates = None




    class DocumentContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def EOF(self):
            return self.getToken(CVMLParser.EOF, 0)

        def header(self):
            return self.getTypedRuleContext(CVMLParser.HeaderContext,0)


        def block(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(CVMLParser.BlockContext)
            else:
                return self.getTypedRuleContext(CVMLParser.BlockContext,i)


        def getRuleIndex(self):
            return CVMLParser.RULE_document

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitDocument" ):
                return visitor.visitDocument(self)
            else:
                return visitor.visitChildren(self)




    def document(self):

        localctx = CVMLParser.DocumentContext(self, self._ctx, self.state)
        self.enterRule(localctx, 0, self.RULE_document)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 23
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if _la==10:
                self.state = 22
                self.header()


            self.state = 28
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            while (((_la) & ~0x3f) == 0 and ((1 << _la) & 260096) != 0):
                self.state = 25
                self.block()
                self.state = 30
                self._errHandler.sync(self)
                _la = self._input.LA(1)

            self.state = 31
            self.match(CVMLParser.EOF)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class HeaderContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def CVML(self):
            return self.getToken(CVMLParser.CVML, 0)

        def VERSION(self):
            return self.getToken(CVMLParser.VERSION, 0)

        def getRuleIndex(self):
            return CVMLParser.RULE_header

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitHeader" ):
                return visitor.visitHeader(self)
            else:
                return visitor.visitChildren(self)




    def header(self):

        localctx = CVMLParser.HeaderContext(self, self._ctx, self.state)
        self.enterRule(localctx, 2, self.RULE_header)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 33
            self.match(CVMLParser.CVML)
            self.state = 34
            self.match(CVMLParser.VERSION)
            self.state = 35
            self.match(CVMLParser.T__0)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class BlockContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser
            self.kind = None # Token
            self.title = None # Token

        def PERSON(self):
            return self.getToken(CVMLParser.PERSON, 0)

        def EDUCATION(self):
            return self.getToken(CVMLParser.EDUCATION, 0)

        def EXPERIENCE(self):
            return self.getToken(CVMLParser.EXPERIENCE, 0)

        def PROJECT(self):
            return self.getToken(CVMLParser.PROJECT, 0)

        def SKILLS(self):
            return self.getToken(CVMLParser.SKILLS, 0)

        def AWARD(self):
            return self.getToken(CVMLParser.AWARD, 0)

        def VIEW(self):
            return self.getToken(CVMLParser.VIEW, 0)

        def member(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(CVMLParser.MemberContext)
            else:
                return self.getTypedRuleContext(CVMLParser.MemberContext,i)


        def STRING(self):
            return self.getToken(CVMLParser.STRING, 0)

        def getRuleIndex(self):
            return CVMLParser.RULE_block

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitBlock" ):
                return visitor.visitBlock(self)
            else:
                return visitor.visitChildren(self)




    def block(self):

        localctx = CVMLParser.BlockContext(self, self._ctx, self.state)
        self.enterRule(localctx, 4, self.RULE_block)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 37
            localctx.kind = self._input.LT(1)
            _la = self._input.LA(1)
            if not((((_la) & ~0x3f) == 0 and ((1 << _la) & 260096) != 0)):
                localctx.kind = self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
            self.state = 39
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if _la==28:
                self.state = 38
                localctx.title = self.match(CVMLParser.STRING)


            self.state = 41
            self.match(CVMLParser.T__1)
            self.state = 45
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            while _la==18 or _la==27:
                self.state = 42
                self.member()
                self.state = 47
                self._errHandler.sync(self)
                _la = self._input.LA(1)

            self.state = 48
            self.match(CVMLParser.T__2)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class MemberContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def field(self):
            return self.getTypedRuleContext(CVMLParser.FieldContext,0)


        def claim(self):
            return self.getTypedRuleContext(CVMLParser.ClaimContext,0)


        def getRuleIndex(self):
            return CVMLParser.RULE_member

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitMember" ):
                return visitor.visitMember(self)
            else:
                return visitor.visitChildren(self)




    def member(self):

        localctx = CVMLParser.MemberContext(self, self._ctx, self.state)
        self.enterRule(localctx, 6, self.RULE_member)
        try:
            self.state = 52
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [27]:
                self.enterOuterAlt(localctx, 1)
                self.state = 50
                self.field()
                pass
            elif token in [18]:
                self.enterOuterAlt(localctx, 2)
                self.state = 51
                self.claim()
                pass
            else:
                raise NoViableAltException(self)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class FieldContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser
            self.name = None # Token

        def value(self):
            return self.getTypedRuleContext(CVMLParser.ValueContext,0)


        def IDENT(self):
            return self.getToken(CVMLParser.IDENT, 0)

        def getRuleIndex(self):
            return CVMLParser.RULE_field

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitField" ):
                return visitor.visitField(self)
            else:
                return visitor.visitChildren(self)




    def field(self):

        localctx = CVMLParser.FieldContext(self, self._ctx, self.state)
        self.enterRule(localctx, 8, self.RULE_field)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 54
            localctx.name = self.match(CVMLParser.IDENT)
            self.state = 55
            self.match(CVMLParser.T__3)
            self.state = 56
            self.value()
            self.state = 57
            self.match(CVMLParser.T__0)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ClaimContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser
            self.text = None # Token

        def CLAIM(self):
            return self.getToken(CVMLParser.CLAIM, 0)

        def composed(self):
            return self.getTypedRuleContext(CVMLParser.ComposedContext,0)


        def STRING(self):
            return self.getToken(CVMLParser.STRING, 0)

        def attr(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(CVMLParser.AttrContext)
            else:
                return self.getTypedRuleContext(CVMLParser.AttrContext,i)


        def getRuleIndex(self):
            return CVMLParser.RULE_claim

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitClaim" ):
                return visitor.visitClaim(self)
            else:
                return visitor.visitChildren(self)




    def claim(self):

        localctx = CVMLParser.ClaimContext(self, self._ctx, self.state)
        self.enterRule(localctx, 10, self.RULE_claim)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 59
            self.match(CVMLParser.CLAIM)
            self.state = 62
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [28]:
                self.state = 60
                localctx.text = self.match(CVMLParser.STRING)
                pass
            elif token in [27]:
                self.state = 61
                self.composed()
                pass
            else:
                raise NoViableAltException(self)

            self.state = 67
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            while (((_la) & ~0x3f) == 0 and ((1 << _la) & 16252928) != 0):
                self.state = 64
                self.attr()
                self.state = 69
                self._errHandler.sync(self)
                _la = self._input.LA(1)

            self.state = 70
            self.match(CVMLParser.T__0)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ComposedContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser
            self.verb = None # Token

        def slot(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(CVMLParser.SlotContext)
            else:
                return self.getTypedRuleContext(CVMLParser.SlotContext,i)


        def IDENT(self):
            return self.getToken(CVMLParser.IDENT, 0)

        def getRuleIndex(self):
            return CVMLParser.RULE_composed

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitComposed" ):
                return visitor.visitComposed(self)
            else:
                return visitor.visitChildren(self)




    def composed(self):

        localctx = CVMLParser.ComposedContext(self, self._ctx, self.state)
        self.enterRule(localctx, 12, self.RULE_composed)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 72
            localctx.verb = self.match(CVMLParser.IDENT)
            self.state = 73
            self.match(CVMLParser.T__4)
            self.state = 74
            self.slot()
            self.state = 79
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            while _la==6:
                self.state = 75
                self.match(CVMLParser.T__5)
                self.state = 76
                self.slot()
                self.state = 81
                self._errHandler.sync(self)
                _la = self._input.LA(1)

            self.state = 82
            self.match(CVMLParser.T__6)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class SlotContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser
            self.name = None # Token

        def slotvalue(self):
            return self.getTypedRuleContext(CVMLParser.SlotvalueContext,0)


        def IDENT(self):
            return self.getToken(CVMLParser.IDENT, 0)

        def getRuleIndex(self):
            return CVMLParser.RULE_slot

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitSlot" ):
                return visitor.visitSlot(self)
            else:
                return visitor.visitChildren(self)




    def slot(self):

        localctx = CVMLParser.SlotContext(self, self._ctx, self.state)
        self.enterRule(localctx, 14, self.RULE_slot)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 84
            localctx.name = self.match(CVMLParser.IDENT)
            self.state = 85
            self.match(CVMLParser.T__3)
            self.state = 86
            self.slotvalue()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class SlotvalueContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return CVMLParser.RULE_slotvalue

     
        def copyFrom(self, ctx:ParserRuleContext):
            super().copyFrom(ctx)



    class SlotStringContext(SlotvalueContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a CVMLParser.SlotvalueContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def STRING(self):
            return self.getToken(CVMLParser.STRING, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitSlotString" ):
                return visitor.visitSlotString(self)
            else:
                return visitor.visitChildren(self)


    class SlotListContext(SlotvalueContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a CVMLParser.SlotvalueContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def STRING(self, i:int=None):
            if i is None:
                return self.getTokens(CVMLParser.STRING)
            else:
                return self.getToken(CVMLParser.STRING, i)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitSlotList" ):
                return visitor.visitSlotList(self)
            else:
                return visitor.visitChildren(self)



    def slotvalue(self):

        localctx = CVMLParser.SlotvalueContext(self, self._ctx, self.state)
        self.enterRule(localctx, 16, self.RULE_slotvalue)
        self._la = 0 # Token type
        try:
            self.state = 101
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [28]:
                localctx = CVMLParser.SlotStringContext(self, localctx)
                self.enterOuterAlt(localctx, 1)
                self.state = 88
                self.match(CVMLParser.STRING)
                pass
            elif token in [8]:
                localctx = CVMLParser.SlotListContext(self, localctx)
                self.enterOuterAlt(localctx, 2)
                self.state = 89
                self.match(CVMLParser.T__7)
                self.state = 98
                self._errHandler.sync(self)
                _la = self._input.LA(1)
                if _la==28:
                    self.state = 90
                    self.match(CVMLParser.STRING)
                    self.state = 95
                    self._errHandler.sync(self)
                    _la = self._input.LA(1)
                    while _la==6:
                        self.state = 91
                        self.match(CVMLParser.T__5)
                        self.state = 92
                        self.match(CVMLParser.STRING)
                        self.state = 97
                        self._errHandler.sync(self)
                        _la = self._input.LA(1)



                self.state = 100
                self.match(CVMLParser.T__8)
                pass
            else:
                raise NoViableAltException(self)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class AttrContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser
            self.status = None # Token

        def CLAIMED(self):
            return self.getToken(CVMLParser.CLAIMED, 0)

        def VERIFIED(self):
            return self.getToken(CVMLParser.VERIFIED, 0)

        def EVIDENCE(self):
            return self.getToken(CVMLParser.EVIDENCE, 0)

        def STRING(self, i:int=None):
            if i is None:
                return self.getTokens(CVMLParser.STRING)
            else:
                return self.getToken(CVMLParser.STRING, i)

        def USES(self):
            return self.getToken(CVMLParser.USES, 0)

        def TAGGED(self):
            return self.getToken(CVMLParser.TAGGED, 0)

        def getRuleIndex(self):
            return CVMLParser.RULE_attr

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitAttr" ):
                return visitor.visitAttr(self)
            else:
                return visitor.visitChildren(self)




    def attr(self):

        localctx = CVMLParser.AttrContext(self, self._ctx, self.state)
        self.enterRule(localctx, 18, self.RULE_attr)
        self._la = 0 # Token type
        try:
            self.state = 137
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [19, 20]:
                self.enterOuterAlt(localctx, 1)
                self.state = 103
                localctx.status = self._input.LT(1)
                _la = self._input.LA(1)
                if not(_la==19 or _la==20):
                    localctx.status = self._errHandler.recoverInline(self)
                else:
                    self._errHandler.reportMatch(self)
                    self.consume()
                pass
            elif token in [21]:
                self.enterOuterAlt(localctx, 2)
                self.state = 104
                self.match(CVMLParser.EVIDENCE)
                self.state = 105
                self.match(CVMLParser.T__4)
                self.state = 106
                self.match(CVMLParser.STRING)
                self.state = 111
                self._errHandler.sync(self)
                _la = self._input.LA(1)
                while _la==6:
                    self.state = 107
                    self.match(CVMLParser.T__5)
                    self.state = 108
                    self.match(CVMLParser.STRING)
                    self.state = 113
                    self._errHandler.sync(self)
                    _la = self._input.LA(1)

                self.state = 114
                self.match(CVMLParser.T__6)
                pass
            elif token in [22]:
                self.enterOuterAlt(localctx, 3)
                self.state = 115
                self.match(CVMLParser.USES)
                self.state = 116
                self.match(CVMLParser.T__4)
                self.state = 117
                self.match(CVMLParser.STRING)
                self.state = 122
                self._errHandler.sync(self)
                _la = self._input.LA(1)
                while _la==6:
                    self.state = 118
                    self.match(CVMLParser.T__5)
                    self.state = 119
                    self.match(CVMLParser.STRING)
                    self.state = 124
                    self._errHandler.sync(self)
                    _la = self._input.LA(1)

                self.state = 125
                self.match(CVMLParser.T__6)
                pass
            elif token in [23]:
                self.enterOuterAlt(localctx, 4)
                self.state = 126
                self.match(CVMLParser.TAGGED)
                self.state = 127
                self.match(CVMLParser.T__4)
                self.state = 128
                self.match(CVMLParser.STRING)
                self.state = 133
                self._errHandler.sync(self)
                _la = self._input.LA(1)
                while _la==6:
                    self.state = 129
                    self.match(CVMLParser.T__5)
                    self.state = 130
                    self.match(CVMLParser.STRING)
                    self.state = 135
                    self._errHandler.sync(self)
                    _la = self._input.LA(1)

                self.state = 136
                self.match(CVMLParser.T__6)
                pass
            else:
                raise NoViableAltException(self)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ValueContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return CVMLParser.RULE_value

     
        def copyFrom(self, ctx:ParserRuleContext):
            super().copyFrom(ctx)



    class PresentValueContext(ValueContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a CVMLParser.ValueContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def PRESENT(self):
            return self.getToken(CVMLParser.PRESENT, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitPresentValue" ):
                return visitor.visitPresentValue(self)
            else:
                return visitor.visitChildren(self)


    class DateValueContext(ValueContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a CVMLParser.ValueContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def DATE(self):
            return self.getToken(CVMLParser.DATE, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitDateValue" ):
                return visitor.visitDateValue(self)
            else:
                return visitor.visitChildren(self)


    class ListValueContext(ValueContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a CVMLParser.ValueContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def STRING(self, i:int=None):
            if i is None:
                return self.getTokens(CVMLParser.STRING)
            else:
                return self.getToken(CVMLParser.STRING, i)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitListValue" ):
                return visitor.visitListValue(self)
            else:
                return visitor.visitChildren(self)


    class StringValueContext(ValueContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a CVMLParser.ValueContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def STRING(self):
            return self.getToken(CVMLParser.STRING, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitStringValue" ):
                return visitor.visitStringValue(self)
            else:
                return visitor.visitChildren(self)



    def value(self):

        localctx = CVMLParser.ValueContext(self, self._ctx, self.state)
        self.enterRule(localctx, 20, self.RULE_value)
        self._la = 0 # Token type
        try:
            self.state = 154
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [28]:
                localctx = CVMLParser.StringValueContext(self, localctx)
                self.enterOuterAlt(localctx, 1)
                self.state = 139
                self.match(CVMLParser.STRING)
                pass
            elif token in [26]:
                localctx = CVMLParser.DateValueContext(self, localctx)
                self.enterOuterAlt(localctx, 2)
                self.state = 140
                self.match(CVMLParser.DATE)
                pass
            elif token in [24]:
                localctx = CVMLParser.PresentValueContext(self, localctx)
                self.enterOuterAlt(localctx, 3)
                self.state = 141
                self.match(CVMLParser.PRESENT)
                pass
            elif token in [8]:
                localctx = CVMLParser.ListValueContext(self, localctx)
                self.enterOuterAlt(localctx, 4)
                self.state = 142
                self.match(CVMLParser.T__7)
                self.state = 151
                self._errHandler.sync(self)
                _la = self._input.LA(1)
                if _la==28:
                    self.state = 143
                    self.match(CVMLParser.STRING)
                    self.state = 148
                    self._errHandler.sync(self)
                    _la = self._input.LA(1)
                    while _la==6:
                        self.state = 144
                        self.match(CVMLParser.T__5)
                        self.state = 145
                        self.match(CVMLParser.STRING)
                        self.state = 150
                        self._errHandler.sync(self)
                        _la = self._input.LA(1)



                self.state = 153
                self.match(CVMLParser.T__8)
                pass
            else:
                raise NoViableAltException(self)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx





